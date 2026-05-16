"""
Pydantic models for the Etsy Trending Product Finder.
Defines all request/response schemas used across the application.
"""

from datetime import datetime
from typing import Literal, Optional

from pydantic import BaseModel, Field


# ── Request Models ──────────────────────────────────────────────────────────

class SearchRequest(BaseModel):
    """Incoming search request from the frontend."""
    keyword: str = Field(..., min_length=1, max_length=200, description="Search keyword or niche")
    niche: Optional[str] = Field(None, description="Optional niche category")
    limit: int = Field(20, ge=1, le=100, description="Max listings to return")


# ── Etsy Data Models ────────────────────────────────────────────────────────

class EtsyListing(BaseModel):
    """Represents a single Etsy product listing."""
    listing_id: str
    title: str
    description: str = ""
    price: float
    currency: str = "USD"
    quantity: int = 0
    tags: list[str] = Field(default_factory=list)
    num_favorers: int = 0
    views: int = 0
    url: str = ""
    shop_name: str = ""
    created_timestamp: int = 0
    taxonomy_id: int = 0
    image_url: str = ""
    num_reviews: int = 0
    badge: str = ""


# ── Trend Data Models ───────────────────────────────────────────────────────

class TrendData(BaseModel):
    """Google Trends data for a keyword."""
    keyword: str
    interest_over_time: list[float] = Field(default_factory=list)
    related_queries: list[str] = Field(default_factory=list)
    trend_direction: Literal["rising", "stable", "declining"] = "stable"


# ── Scoring Models ──────────────────────────────────────────────────────────

class ProductScore(BaseModel):
    """Computed scores for a single product listing."""
    listing_id: str
    trend_score: float = Field(0.0, ge=0, le=100)
    demand_score: float = Field(0.0, ge=0, le=100)
    competition_score: float = Field(0.0, ge=0, le=100)
    opportunity_score: float = Field(0.0, ge=0, le=100)
    composite_score: float = Field(0.0, ge=0, le=100)


# ── AI Insight Models ───────────────────────────────────────────────────────

class AIInsight(BaseModel):
    """AI-generated market insight for a product listing."""
    listing_id: str
    summary: str = ""
    winning_tags: list[str] = Field(default_factory=list)
    suggested_price_range: str = ""
    saturation_level: Literal["low", "medium", "high"] = "medium"
    recommendation: str = ""
    error: bool = False


# ── Combined Result Models ──────────────────────────────────────────────────

class ProductResult(BaseModel):
    """Combined result: listing + score + AI insight."""
    listing: EtsyListing
    score: ProductScore
    insight: Optional[AIInsight] = None


class SearchResponse(BaseModel):
    """Complete search response returned to the frontend."""
    keyword: str
    results: list[ProductResult] = Field(default_factory=list)
    trend_data: Optional[TrendData] = None
    generated_at: datetime = Field(default_factory=datetime.utcnow)
    total_results: int = 0
    cached: bool = False


# ── History Models ──────────────────────────────────────────────────────────

class SearchHistoryItem(BaseModel):
    """A record of a past search."""
    keyword: str
    result_count: int
    searched_at: datetime
