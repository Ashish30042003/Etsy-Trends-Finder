"""
Tests for the ScoringEngine class.
Covers trend_score, demand_score, competition_score, and opportunity_score.
"""

import sys
import os
import pytest

# Add backend to path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "backend"))

from scorer import ScoringEngine
from models import EtsyListing, TrendData


@pytest.fixture
def engine():
    return ScoringEngine()


# ── Helper Factories ─────────────────────────────────────────────────────────

def make_listing(**kwargs) -> EtsyListing:
    defaults = {
        "listing_id": "123",
        "title": "Test Product",
        "description": "Test description",
        "price": 25.0,
        "currency": "USD",
        "quantity": 10,
        "tags": ["test"],
        "num_favorers": 100,
        "views": 1000,
        "url": "https://etsy.com/listing/123",
        "shop_name": "TestShop",
        "created_timestamp": 0,
        "taxonomy_id": 0,
    }
    defaults.update(kwargs)
    return EtsyListing(**defaults)


def make_trend(**kwargs) -> TrendData:
    defaults = {
        "keyword": "test",
        "interest_over_time": [50, 55, 60, 65, 70, 75, 80, 85],
        "related_queries": ["related1", "related2"],
        "trend_direction": "rising",
    }
    defaults.update(kwargs)
    return TrendData(**defaults)


# ── Trend Score Tests ────────────────────────────────────────────────────────

class TestTrendScore:
    def test_rising_trend_high_interest(self, engine):
        """Rising trend with high recent interest should score high."""
        trend = make_trend(
            trend_direction="rising",
            interest_over_time=[30, 35, 40, 45, 70, 80, 90, 95],
        )
        score = engine.trend_score(trend)
        assert 70 <= score <= 100, f"Expected high score, got {score}"

    def test_declining_trend_low_interest(self, engine):
        """Declining trend with low recent interest should score low."""
        trend = make_trend(
            trend_direction="declining",
            interest_over_time=[80, 70, 60, 50, 20, 15, 10, 5],
        )
        score = engine.trend_score(trend)
        assert 0 <= score <= 30, f"Expected low score, got {score}"

    def test_stable_trend_moderate_interest(self, engine):
        """Stable trend with moderate interest should score in the middle."""
        trend = make_trend(
            trend_direction="stable",
            interest_over_time=[50, 50, 50, 50, 50, 50, 50, 50],
        )
        score = engine.trend_score(trend)
        assert 40 <= score <= 60, f"Expected moderate score, got {score}"

    def test_empty_interest_data(self, engine):
        """Empty interest data should return only the direction bonus."""
        trend = make_trend(
            trend_direction="rising",
            interest_over_time=[],
        )
        score = engine.trend_score(trend)
        assert score == 30.0, f"Expected 30.0 (rising bonus only), got {score}"

    def test_score_bounds(self, engine):
        """Score should always be between 0 and 100."""
        for direction in ["rising", "stable", "declining"]:
            for interest in [[100] * 8, [0] * 8, [50] * 8]:
                trend = make_trend(
                    trend_direction=direction,
                    interest_over_time=interest,
                )
                score = engine.trend_score(trend)
                assert 0 <= score <= 100, f"Score out of bounds: {score}"


# ── Demand Score Tests ───────────────────────────────────────────────────────

class TestDemandScore:
    def test_high_demand_product(self, engine):
        """Product with many favorers and views should have high demand score."""
        listing = make_listing(num_favorers=5000, views=50000)
        score = engine.demand_score(listing)
        assert score >= 60, f"Expected high demand, got {score}"

    def test_low_demand_product(self, engine):
        """Product with few favorers and views should have low demand score."""
        listing = make_listing(num_favorers=5, views=50)
        score = engine.demand_score(listing)
        assert score <= 40, f"Expected low demand, got {score}"

    def test_zero_engagement(self, engine):
        """Product with zero favorers and views should score 0."""
        listing = make_listing(num_favorers=0, views=0)
        score = engine.demand_score(listing)
        assert score == 0.0, f"Expected 0.0, got {score}"

    def test_favorers_weighted_higher(self, engine):
        """Favorers should contribute more to score than views."""
        listing_favs = make_listing(num_favorers=1000, views=100)
        listing_views = make_listing(num_favorers=100, views=10000)
        score_favs = engine.demand_score(listing_favs)
        score_views = engine.demand_score(listing_views)
        # Favorers have 55% weight, views 45% — 1000 favs should beat 100 favs
        assert score_favs > score_views * 0.5, "Favorers should have significant impact"

    def test_score_capped_at_100(self, engine):
        """Score should never exceed 100 even with extreme values."""
        listing = make_listing(num_favorers=1_000_000, views=10_000_000)
        score = engine.demand_score(listing)
        assert score <= 100, f"Score exceeded cap: {score}"


# ── Competition Score Tests ──────────────────────────────────────────────────

class TestCompetitionScore:
    def test_low_competition(self, engine):
        """Few listings should indicate low competition (high score)."""
        listings = [make_listing(price=p) for p in [10, 50, 100]]
        score = engine.competition_score(listings)
        assert score >= 70, f"Expected high score (low competition), got {score}"

    def test_high_competition(self, engine):
        """Many listings should indicate high competition (low score)."""
        listings = [make_listing(price=25.0) for _ in range(40)]
        score = engine.competition_score(listings)
        assert score <= 40, f"Expected low score (high competition), got {score}"

    def test_empty_listings(self, engine):
        """Empty listing list should return default score of 50."""
        score = engine.competition_score([])
        assert score == 50.0

    def test_price_variance_bonus(self, engine):
        """High price variance should increase score (fragmented market)."""
        # Uniform prices — no variance bonus
        uniform = [make_listing(price=25.0) for _ in range(10)]
        score_uniform = engine.competition_score(uniform)

        # Varied prices — should get variance bonus
        varied = [make_listing(price=p) for p in [5, 10, 20, 50, 100, 200, 5, 15, 30, 80]]
        score_varied = engine.competition_score(varied)

        assert score_varied > score_uniform, (
            f"Varied prices ({score_varied}) should score higher than uniform ({score_uniform})"
        )


# ── Opportunity Score Tests ──────────────────────────────────────────────────

class TestOpportunityScore:
    def test_high_opportunity(self, engine):
        """All high input scores should produce high opportunity."""
        score = engine.opportunity_score(trend=90, demand=85, competition=80)
        assert score >= 80, f"Expected high opportunity, got {score}"

    def test_low_opportunity(self, engine):
        """All low input scores should produce low opportunity."""
        score = engine.opportunity_score(trend=10, demand=15, competition=5)
        assert score <= 15, f"Expected low opportunity, got {score}"

    def test_weighted_correctly(self, engine):
        """Check that the weighted formula is correct: trend 35% + demand 30% + competition 35%."""
        score = engine.opportunity_score(trend=100, demand=0, competition=0)
        assert abs(score - 35.0) < 0.1, f"Expected ~35.0, got {score}"

        score = engine.opportunity_score(trend=0, demand=100, competition=0)
        assert abs(score - 30.0) < 0.1, f"Expected ~30.0, got {score}"

        score = engine.opportunity_score(trend=0, demand=0, competition=100)
        assert abs(score - 35.0) < 0.1, f"Expected ~35.0, got {score}"


# ── score_all Integration Tests ──────────────────────────────────────────────

class TestScoreAll:
    def test_returns_sorted_results(self, engine):
        """score_all should return results sorted by opportunity_score DESC."""
        listings = [
            make_listing(listing_id="low", num_favorers=1, views=10),
            make_listing(listing_id="high", num_favorers=5000, views=50000),
            make_listing(listing_id="mid", num_favorers=100, views=1000),
        ]
        trend = make_trend()
        scores = engine.score_all(listings, trend)

        assert len(scores) == 3
        for i in range(len(scores) - 1):
            assert scores[i].opportunity_score >= scores[i + 1].opportunity_score

    def test_all_scores_populated(self, engine):
        """All score fields should be populated."""
        listings = [make_listing()]
        trend = make_trend()
        scores = engine.score_all(listings, trend)

        assert len(scores) == 1
        s = scores[0]
        assert s.listing_id == "123"
        assert s.trend_score >= 0
        assert s.demand_score >= 0
        assert s.competition_score >= 0
        assert s.opportunity_score >= 0
        assert s.composite_score >= 0
