# Coding Agent Prompt — Etsy Trending Product Finder

Use this prompt with Claude Code, Cursor, or any agentic coding assistant.

---

## PROMPT (copy-paste ready)

```
You are an expert full-stack developer and data engineer. Build a complete, production-ready
Etsy Trending Product Finder application from scratch. Follow every instruction carefully
and implement each module fully — do not skip, stub, or leave placeholder comments.

---

## PROJECT GOAL

Build a web application that allows users to:
1. Enter a keyword, niche, or product skill (e.g. "macramé", "digital planner", "laser engraving")
2. Automatically fetch and analyze Etsy product listings + external trend signals
3. Score each product by: trend momentum, demand, competition level, and profit opportunity
4. Display ranked results in a clean dashboard with charts
5. Export data as CSV or JSON

---

## TECH STACK

- Backend: Python 3.11+, FastAPI, async/await throughout
- Frontend: Next.js 14 (App Router), TypeScript, Tailwind CSS, Recharts
- Database: SQLite for dev (use SQLAlchemy ORM; swap to PostgreSQL for prod)
- Etsy data: Etsy Open API v3 (https://developers.etsy.com/documentation/)
- Trend signals: pytrends library (Google Trends)
- Scraping fallback: Playwright (async) for data Etsy API does not expose
- AI analysis: Anthropic Claude API (model: claude-sonnet-4-20250514)
- Export: pandas for CSV, standard json module for JSON
- Env config: python-dotenv

---

## DIRECTORY STRUCTURE

Create exactly this structure:

etsy-trend-finder/
├── backend/
│   ├── main.py
│   ├── etsy_client.py
│   ├── scraper.py
│   ├── trends.py
│   ├── scorer.py
│   ├── ai_analyzer.py
│   ├── exporter.py
│   ├── models.py
│   ├── database.py
│   └── requirements.txt
├── frontend/
│   ├── app/
│   │   ├── layout.tsx
│   │   ├── page.tsx
│   │   └── api/
│   │       └── search/route.ts
│   ├── components/
│   │   ├── SearchBar.tsx
│   │   ├── ProductTable.tsx
│   │   ├── TrendChart.tsx
│   │   ├── InsightCard.tsx
│   │   └── ExportButton.tsx
│   ├── types/index.ts
│   ├── package.json
│   └── tailwind.config.ts
├── tests/
│   ├── test_scorer.py
│   ├── test_etsy_client.py
│   └── test_ai_analyzer.py
├── .env.example
└── README.md

---

## MODULE SPECIFICATIONS

### 1. backend/models.py
Define all Pydantic models:

- SearchRequest: { keyword: str, niche: Optional[str], limit: int = 20 }
- EtsyListing: { listing_id, title, description, price, currency, quantity, tags: list[str],
    num_favorers, views, url, shop_name, created_timestamp, taxonomy_id }
- TrendData: { keyword: str, interest_over_time: list[float], related_queries: list[str],
    trend_direction: Literal["rising", "stable", "declining"] }
- ProductScore: { listing_id, trend_score: float, demand_score: float,
    competition_score: float, opportunity_score: float, composite_score: float }
- AIInsight: { listing_id, summary: str, winning_tags: list[str], suggested_price_range: str,
    saturation_level: Literal["low","medium","high"], recommendation: str }
- ProductResult: combines EtsyListing + ProductScore + AIInsight
- SearchResponse: { keyword: str, results: list[ProductResult], generated_at: datetime }

### 2. backend/etsy_client.py
Build an async EtsyClient class:

- __init__(self, api_key: str) — store key, create httpx.AsyncClient
- async search_listings(keyword: str, limit: int = 20, sort_on: str = "score") -> list[EtsyListing]
  - Call GET https://openapi.etsy.com/v3/application/listings/active
  - Params: keywords=keyword, limit=limit, sort_on=sort_on, includes=["Images","Shop"]
  - Map response to EtsyListing model
  - Handle rate limits with exponential backoff (max 3 retries)
  - Raise EtsyAPIError on non-200 responses
- async get_shop_stats(shop_id: str) -> dict — fetch shop review count and sales
- All methods must include full error handling and logging (use Python logging module)

### 3. backend/scraper.py
Build a PlaywrightScraper class as a fallback / supplement:

- async scrape_bestsellers(keyword: str, limit: int = 20) -> list[dict]
  - Navigate to https://www.etsy.com/search?q={keyword}&explicit=1&order=most_relevant
  - Extract: title, price, num_reviews, num_favorites, shop_name, url, tags, badge (Bestseller/Star Seller)
  - Use CSS selectors — be explicit and robust against minor DOM changes
  - Return list of dicts matching EtsyListing structure
- Implement rate-limiting between requests: random sleep 1.5–3.5 seconds
- Use headless=True browser, handle cookie consent popups
- Wrap entire operation in try/except; log all scraping errors; never crash silently

### 4. backend/trends.py
Build a TrendsClient class:

- async get_trend_data(keyword: str, timeframe: str = "today 3-m") -> TrendData
  - Use pytrends TrendReq
  - build_payload with keyword list, timeframe
  - Get interest_over_time(), related_queries()
  - Determine trend_direction:
    * "rising" if last 4 weeks avg > first 4 weeks avg by 15%+
    * "declining" if last 4 weeks avg < first 4 weeks avg by 15%+
    * "stable" otherwise
  - Handle pytrends exceptions (429, empty data) with retry logic
- async get_related_keywords(keyword: str) -> list[str]
  - Return top 10 rising related queries

### 5. backend/scorer.py
Build a ScoringEngine class with these exact scoring rules:

- trend_score(trend_data: TrendData) -> float (0–100):
  * direction bonus: rising=+30, stable=+15, declining=0
  * recency: normalize last month avg interest to 0–70 range
  
- demand_score(listing: EtsyListing) -> float (0–100):
  * num_favorers normalized (log scale, 1000 favorers = 80 points)
  * views normalized (log scale, 10000 views = 70 points)
  * cap at 100

- competition_score(listings: list[EtsyListing]) -> float (0–100, higher = LESS competition):
  * count listings in result set (more = more competition = lower score)
  * price variance: high variance = fragmented market = opportunity
  * score = 100 - clamp(len(listings) * 2, 0, 60) + price_variance_bonus (0–40)

- opportunity_score(listing, trend, competition) -> float (0–100):
  * weighted composite: trend 35% + demand 30% + competition 35%

- score_all(listings, trend_data) -> list[ProductScore]:
  * Run all scorers, return sorted list by opportunity_score DESC

### 6. backend/ai_analyzer.py
Build an AIAnalyzer class using the Anthropic Python SDK:

- __init__(self, api_key: str): create anthropic.AsyncAnthropic client
- async analyze_products(products: list[ProductResult], keyword: str) -> list[AIInsight]:
  * Batch top 20 products
  * Build a structured prompt (see prompt template below)
  * Call claude-sonnet-4-20250514 with max_tokens=2000
  * Parse JSON response into list[AIInsight]
  * Handle JSON parse errors gracefully (return empty insight with error flag)

AI PROMPT TEMPLATE (use exactly this structure in your code):
"""
You are an expert Etsy market analyst. Analyze these top-ranked Etsy products for the 
search keyword: "{keyword}".

For each product, provide insights in valid JSON array format. Return ONLY the JSON array,
no preamble or markdown.

Products to analyze:
{products_json}

Return a JSON array where each item has:
{{
  "listing_id": <string>,
  "summary": <1-2 sentence market opportunity summary>,
  "winning_tags": [<top 5 most effective tags to use>],
  "suggested_price_range": "<min>-<max> USD",
  "saturation_level": "low" | "medium" | "high",
  "recommendation": <one clear action sentence for a seller>
}}
"""

### 7. backend/main.py
FastAPI app with these endpoints:

- GET /health → { status: "ok" }
- POST /api/search → accepts SearchRequest, returns SearchResponse
  * orchestrate: etsy_client → scraper (if API results < 10) → trends → scorer → ai_analyzer
  * cache results in SQLite for 6 hours by keyword
  * log timing for each step
- GET /api/export/{keyword}?format=csv|json → stream file download
- GET /api/history → list of past searches from DB
- Include CORS middleware for frontend origin
- Include request/response logging middleware
- Global exception handler: always return { error: str, detail: str }

### 8. frontend/components/

SearchBar.tsx:
- Text input with placeholder "Enter keyword, niche or skill..."
- Submit button, loading spinner state
- On submit, call POST /api/search
- Show error toast on failure

ProductTable.tsx:
- Sortable table: Title | Shop | Price | Trend Score | Demand | Competition | Opportunity
- Color-coded opportunity score: green (70+), amber (40–70), red (<40)
- Row click → expand inline with AI insight card
- Pagination: 10 per page

TrendChart.tsx:
- Recharts AreaChart showing interest_over_time for the searched keyword
- X-axis: date, Y-axis: interest (0–100)
- Responsive, with tooltip on hover

InsightCard.tsx:
- Show: summary, winning_tags (as badges), suggested_price_range, saturation_level badge, recommendation
- Saturation badge: green=low, amber=medium, red=high

ExportButton.tsx:
- Two buttons: Export CSV, Export JSON
- Trigger GET /api/export/{keyword}?format=csv|json
- Show download progress

---

## ERROR HANDLING REQUIREMENTS

- Every API call must have try/except with specific error types (not bare Exception)
- All errors must be logged with context (keyword, timestamp, error type)
- Frontend must show user-friendly error messages, never raw stack traces
- Etsy 429 → retry with backoff, show "Rate limited, retrying..." to user
- Empty results → show "No trending products found for this keyword" with suggestions

---

## ENVIRONMENT VARIABLES (.env.example)

ETSY_API_KEY=your_etsy_api_key_here
ANTHROPIC_API_KEY=your_anthropic_api_key_here
SERPAPI_KEY=optional_for_google_trends_fallback
DATABASE_URL=sqlite:///./etsy_trends.db
CACHE_TTL_HOURS=6
MAX_LISTINGS_PER_SEARCH=20
LOG_LEVEL=INFO

---

## TESTING REQUIREMENTS

Write pytest tests for:
- scorer.py: test all 4 scoring functions with mocked data (min 3 test cases each)
- etsy_client.py: mock httpx responses, test pagination and error handling
- ai_analyzer.py: mock Anthropic response, test JSON parsing, test malformed JSON fallback

---

## DELIVERABLES

When done, provide:
1. All source files with full implementations (no stubs, no TODOs)
2. requirements.txt with pinned versions
3. README.md with: setup instructions, env var docs, how to run dev server, API reference
4. A sample .env.example

Start by creating the directory structure, then implement modules in this order:
models.py → database.py → etsy_client.py → trends.py → scorer.py → ai_analyzer.py → exporter.py → main.py → frontend → tests → README
```
