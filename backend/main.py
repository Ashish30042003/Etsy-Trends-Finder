"""
FastAPI application for the Etsy Trending Product Finder.
Orchestrates all modules: Etsy API, scraper, trends, scorer, AI analyzer, and exporter.
"""

import logging
import os
import time
from contextlib import asynccontextmanager
from datetime import datetime
from typing import Optional

from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException, Query, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse, StreamingResponse

from ai_analyzer import AIAnalyzer
from database import DatabaseManager
from etsy_client import EtsyAPIError, EtsyClient
from exporter import ExportError, Exporter
from models import (
    AIInsight,
    ProductResult,
    ProductScore,
    SearchRequest,
    SearchResponse,
    TrendData,
)
from scorer import ScoringEngine
from scraper import PlaywrightScraper
from trends import TrendsClient

# ── Load environment variables ──────────────────────────────────────────────
load_dotenv()

# ── Configure logging ───────────────────────────────────────────────────────
LOG_LEVEL = os.getenv("LOG_LEVEL", "INFO").upper()
logging.basicConfig(
    level=getattr(logging, LOG_LEVEL, logging.INFO),
    format="%(asctime)s │ %(levelname)-8s │ %(name)-20s │ %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S",
)
logger = logging.getLogger(__name__)

# ── Configuration ───────────────────────────────────────────────────────────
ETSY_API_KEY = os.getenv("ETSY_API_KEY", "")
AI_PROVIDER = os.getenv("AI_PROVIDER", "anthropic")
DATABASE_URL = os.getenv("DATABASE_URL", "sqlite:///./etsy_trends.db")
CACHE_TTL_HOURS = int(os.getenv("CACHE_TTL_HOURS", "6"))
MAX_LISTINGS = int(os.getenv("MAX_LISTINGS_PER_SEARCH", "20"))

# ── Global instances ────────────────────────────────────────────────────────
db: Optional[DatabaseManager] = None
etsy_client: Optional[EtsyClient] = None
scraper: Optional[PlaywrightScraper] = None
trends_client: Optional[TrendsClient] = None
scoring_engine: Optional[ScoringEngine] = None
ai_analyzer: Optional[AIAnalyzer] = None
exporter: Optional[Exporter] = None

# In-memory cache for last search responses (for export endpoint)
_last_responses: dict[str, SearchResponse] = {}


# ── Lifespan ────────────────────────────────────────────────────────────────
@asynccontextmanager
async def lifespan(app: FastAPI):
    """Initialize and cleanup application resources."""
    global db, etsy_client, scraper, trends_client, scoring_engine, ai_analyzer, exporter

    logger.info("Starting Etsy Trending Product Finder")

    # Initialize database
    db = DatabaseManager(DATABASE_URL)
    db.clear_expired_cache(CACHE_TTL_HOURS)

    # Initialize clients
    if ETSY_API_KEY:
        etsy_client = EtsyClient(ETSY_API_KEY)
        logger.info("Etsy API client initialized")
    else:
        logger.warning("No ETSY_API_KEY found — Etsy API client disabled")

    scraper = PlaywrightScraper()
    trends_client = TrendsClient()
    scoring_engine = ScoringEngine()
    exporter = Exporter()

    try:
        ai_analyzer = AIAnalyzer(provider_name=AI_PROVIDER)
        logger.info("AI analyzer initialized with provider: %s", AI_PROVIDER)
    except ValueError as e:
        logger.warning("AI analyzer disabled: %s", str(e))

    logger.info("All services initialized successfully")
    yield

    # Cleanup
    logger.info("Shutting down services")
    if etsy_client:
        await etsy_client.close()
    if scraper:
        await scraper.close()


# ── FastAPI App ─────────────────────────────────────────────────────────────
app = FastAPI(
    title="Etsy Trending Product Finder",
    description="Find and analyze trending Etsy products with AI-powered insights",
    version="1.0.0",
    lifespan=lifespan,
)

# CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:3000", "http://127.0.0.1:3000", "*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# ── Middleware: Request/Response Logging ─────────────────────────────────────
@app.middleware("http")
async def log_requests(request: Request, call_next):
    """Log all incoming requests and outgoing responses with timing."""
    start = time.perf_counter()
    logger.info("→ %s %s", request.method, request.url.path)

    try:
        response = await call_next(request)
        elapsed = (time.perf_counter() - start) * 1000
        logger.info(
            "← %s %s → %d (%.1fms)",
            request.method, request.url.path, response.status_code, elapsed,
        )
        return response
    except Exception as e:
        elapsed = (time.perf_counter() - start) * 1000
        logger.error(
            "← %s %s → ERROR (%.1fms): %s",
            request.method, request.url.path, elapsed, str(e),
        )
        raise


# ── Global Exception Handler ────────────────────────────────────────────────
@app.exception_handler(Exception)
async def global_exception_handler(request: Request, exc: Exception):
    """Catch-all error handler returning structured JSON errors."""
    logger.error("Unhandled exception on %s: %s", request.url.path, str(exc))
    return JSONResponse(
        status_code=500,
        content={
            "error": "Internal Server Error",
            "detail": str(exc),
        },
    )


@app.exception_handler(HTTPException)
async def http_exception_handler(request: Request, exc: HTTPException):
    """Handle HTTP exceptions with structured JSON."""
    return JSONResponse(
        status_code=exc.status_code,
        content={
            "error": exc.detail,
            "detail": str(exc.detail),
        },
    )


# ── Endpoints ───────────────────────────────────────────────────────────────


@app.get("/health")
async def health_check():
    """Health check endpoint."""
    return {
        "status": "ok",
        "timestamp": datetime.utcnow().isoformat(),
        "services": {
            "etsy_api": etsy_client is not None,
            "ai_analyzer": ai_analyzer is not None,
            "database": db is not None,
        },
    }


@app.post("/api/search", response_model=SearchResponse)
async def search_products(request: SearchRequest):
    """
    Search for trending Etsy products with full analysis pipeline.

    Pipeline: Etsy API → Scraper fallback → Google Trends → Scorer → AI Analyzer
    """
    keyword = request.keyword.strip()
    limit = min(request.limit, MAX_LISTINGS)

    logger.info("═══ SEARCH: '%s' (limit=%d) ═══", keyword, limit)
    step_times: dict[str, float] = {}

    # ── Step 0: Check cache ──
    t0 = time.perf_counter()
    if db:
        cached = db.get_cached_results(keyword, CACHE_TTL_HOURS)
        if cached:
            step_times["cache_check"] = (time.perf_counter() - t0) * 1000
            logger.info("Returning cached results (%.1fms)", step_times["cache_check"])
            _last_responses[keyword.lower()] = cached
            return cached
    step_times["cache_check"] = (time.perf_counter() - t0) * 1000

    # ── Step 1: Fetch Etsy listings ──
    t1 = time.perf_counter()
    listings = []

    if etsy_client:
        try:
            listings = await etsy_client.search_listings(keyword, limit)
        except EtsyAPIError as e:
            logger.warning("Etsy API failed: %s — falling back to scraper", str(e))

    step_times["etsy_api"] = (time.perf_counter() - t1) * 1000
    logger.info("Etsy API: %d listings (%.1fms)", len(listings), step_times["etsy_api"])

    # ── Step 2: Scraper fallback if API results are low ──
    if len(listings) < 10:
        t2 = time.perf_counter()
        try:
            scraped = await scraper.scrape_bestsellers(keyword, limit)
            # Merge scraped results (avoid duplicates by listing_id)
            existing_ids = {l.listing_id for l in listings}
            for s in scraped:
                if s.listing_id and s.listing_id not in existing_ids:
                    listings.append(s)
                    existing_ids.add(s.listing_id)
        except Exception as e:
            logger.warning("Scraper fallback failed: %s", str(e))
        step_times["scraper"] = (time.perf_counter() - t2) * 1000
        logger.info("Scraper: total %d listings (%.1fms)", len(listings), step_times["scraper"])

    if not listings:
        raise HTTPException(
            status_code=404,
            detail=f"No trending products found for '{keyword}'. "
                   f"Try a different keyword or check your API key.",
        )

    # Limit results
    listings = listings[:limit]

    # ── Step 3: Fetch Google Trends data ──
    t3 = time.perf_counter()
    trend_data = TrendData(keyword=keyword, interest_over_time=[], related_queries=[], trend_direction="stable")
    try:
        trend_data = await trends_client.get_trend_data(keyword)
    except Exception as e:
        logger.warning("Google Trends failed: %s — using default trend data", str(e))
    step_times["trends"] = (time.perf_counter() - t3) * 1000
    logger.info("Trends: direction=%s (%.1fms)", trend_data.trend_direction, step_times["trends"])

    # ── Step 4: Score listings ──
    t4 = time.perf_counter()
    scores = scoring_engine.score_all(listings, trend_data)
    step_times["scoring"] = (time.perf_counter() - t4) * 1000
    logger.info("Scoring: %d scored (%.1fms)", len(scores), step_times["scoring"])

    # ── Step 5: Build combined results ──
    score_map = {s.listing_id: s for s in scores}
    listing_map = {l.listing_id: l for l in listings}

    results: list[ProductResult] = []
    for s in scores:
        listing = listing_map.get(s.listing_id)
        if listing:
            results.append(ProductResult(
                listing=listing,
                score=s,
                insight=None,
            ))

    # ── Step 6: AI analysis ──
    t5 = time.perf_counter()
    if ai_analyzer and results:
        try:
            insights = await ai_analyzer.analyze_products(results, keyword)
            insight_map = {i.listing_id: i for i in insights}
            for r in results:
                r.insight = insight_map.get(r.listing.listing_id)
        except Exception as e:
            logger.warning("AI analysis failed: %s", str(e))
    step_times["ai_analysis"] = (time.perf_counter() - t5) * 1000
    logger.info("AI: %d insights (%.1fms)", sum(1 for r in results if r.insight), step_times["ai_analysis"])

    # ── Build response ──
    response = SearchResponse(
        keyword=keyword,
        results=results,
        trend_data=trend_data,
        generated_at=datetime.utcnow(),
        total_results=len(results),
        cached=False,
    )

    # ── Cache results ──
    if db:
        db.cache_results(keyword, response)
        db.add_search_history(keyword, len(results))

    # Store in memory for export
    _last_responses[keyword.lower()] = response

    total_time = sum(step_times.values())
    logger.info(
        "═══ SEARCH COMPLETE: '%s' → %d results in %.1fms ═══\n"
        "  Timings: %s",
        keyword, len(results), total_time,
        " | ".join(f"{k}={v:.0f}ms" for k, v in step_times.items()),
    )

    return response


@app.get("/api/export/{keyword}")
async def export_results(
    keyword: str,
    format: str = Query("csv", pattern="^(csv|json)$"),
):
    """
    Export search results as CSV or JSON file download.

    Args:
        keyword: The search keyword to export results for.
        format: Export format — 'csv' or 'json'.
    """
    keyword_lower = keyword.lower().strip()

    # Try in-memory cache first, then database
    response = _last_responses.get(keyword_lower)
    if not response and db:
        response = db.get_cached_results(keyword, CACHE_TTL_HOURS)

    if not response or not response.results:
        raise HTTPException(
            status_code=404,
            detail=f"No results found for '{keyword}'. Run a search first.",
        )

    try:
        if format == "csv":
            data = exporter.export_csv(response)
            media_type = "text/csv"
            filename = f"etsy_trends_{keyword_lower.replace(' ', '_')}.csv"
        else:
            data = exporter.export_json(response)
            media_type = "application/json"
            filename = f"etsy_trends_{keyword_lower.replace(' ', '_')}.json"

        return StreamingResponse(
            iter([data]),
            media_type=media_type,
            headers={"Content-Disposition": f'attachment; filename="{filename}"'},
        )

    except ExportError as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/api/history")
async def get_search_history():
    """Retrieve list of past searches from the database."""
    if not db:
        return {"history": []}

    history = db.get_search_history(limit=50)
    return {"history": history}


# ── Run with uvicorn ────────────────────────────────────────────────────────
if __name__ == "__main__":
    import uvicorn
    uvicorn.run(
        "main:app",
        host="0.0.0.0",
        port=8000,
        reload=True,
        log_level=LOG_LEVEL.lower(),
    )
