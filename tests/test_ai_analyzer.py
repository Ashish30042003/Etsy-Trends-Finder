"""
Tests for the AIAnalyzer class.
Mocks AI provider responses to test JSON parsing and error handling.
"""

import sys
import os
import json
import pytest
from unittest.mock import AsyncMock, MagicMock, patch

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "backend"))

from ai_analyzer import AIAnalyzer, AIAnalysisError
from models import AIInsight, EtsyListing, ProductResult, ProductScore


# ── Helper Factories ─────────────────────────────────────────────────────────

def make_product_result(listing_id: str = "123") -> ProductResult:
    listing = EtsyListing(
        listing_id=listing_id,
        title="Test Macramé Wall Hanging",
        description="Beautiful handmade piece",
        price=45.0,
        currency="USD",
        quantity=5,
        tags=["macrame", "wall hanging", "boho"],
        num_favorers=250,
        views=3500,
        url=f"https://etsy.com/listing/{listing_id}",
        shop_name="TestShop",
        created_timestamp=0,
        taxonomy_id=0,
    )
    score = ProductScore(
        listing_id=listing_id,
        trend_score=75.0,
        demand_score=60.0,
        competition_score=70.0,
        opportunity_score=68.0,
        composite_score=68.0,
    )
    return ProductResult(listing=listing, score=score, insight=None)


class MockProvider:
    """Mock AI provider for testing."""

    def __init__(self, response_text: str = "", raise_error: bool = False):
        self.response_text = response_text
        self.raise_error = raise_error
        self.name = "MockProvider"

    async def generate(self, prompt: str) -> str:
        if self.raise_error:
            raise AIAnalysisError("Mock provider error")
        return self.response_text


VALID_AI_RESPONSE = json.dumps([
    {
        "listing_id": "123",
        "summary": "Strong market opportunity in the macramé niche with rising demand.",
        "winning_tags": ["macrame", "wall art", "boho decor", "handmade", "gift"],
        "suggested_price_range": "35-65 USD",
        "saturation_level": "medium",
        "recommendation": "Focus on unique designs and bundle offerings to stand out.",
    },
    {
        "listing_id": "456",
        "summary": "Growing demand for plant hangers with limited competition.",
        "winning_tags": ["plant hanger", "macrame", "indoor garden", "boho", "gift"],
        "suggested_price_range": "20-40 USD",
        "saturation_level": "low",
        "recommendation": "Target the indoor gardening community with custom sizes.",
    },
])


# ── Tests ────────────────────────────────────────────────────────────────────

class TestAIAnalyzerInit:
    def test_initializes_with_provider(self):
        """Should initialize with an explicit provider instance."""
        provider = MockProvider()
        analyzer = AIAnalyzer(provider=provider)
        assert analyzer.provider_name == "MockProvider"

    def test_initializes_with_provider_name(self):
        """Should initialize with a provider name (requires env vars)."""
        with patch.dict(os.environ, {"ANTHROPIC_API_KEY": "test_key"}):
            analyzer = AIAnalyzer(provider_name="anthropic")
            assert analyzer.provider_name == "Anthropic"


class TestAnalyzeProducts:
    @pytest.mark.asyncio
    async def test_successful_analysis(self):
        """Should parse valid JSON response into AIInsight objects."""
        provider = MockProvider(response_text=VALID_AI_RESPONSE)
        analyzer = AIAnalyzer(provider=provider)
        products = [make_product_result("123"), make_product_result("456")]

        insights = await analyzer.analyze_products(products, "macrame")

        assert len(insights) == 2
        assert insights[0].listing_id == "123"
        assert insights[0].saturation_level == "medium"
        assert "macrame" in insights[0].winning_tags
        assert insights[0].suggested_price_range == "35-65 USD"
        assert insights[0].error is False

    @pytest.mark.asyncio
    async def test_empty_products_list(self):
        """Should return empty list for empty products input."""
        provider = MockProvider()
        analyzer = AIAnalyzer(provider=provider)

        insights = await analyzer.analyze_products([], "macrame")
        assert insights == []

    @pytest.mark.asyncio
    async def test_malformed_json_fallback(self):
        """Should return fallback insights when AI returns invalid JSON."""
        provider = MockProvider(response_text="This is not valid JSON at all")
        analyzer = AIAnalyzer(provider=provider)
        products = [make_product_result("123")]

        insights = await analyzer.analyze_products(products, "macrame")

        assert len(insights) == 1
        assert insights[0].listing_id == "123"
        assert insights[0].error is True
        assert "Opportunity score" in insights[0].summary

    @pytest.mark.asyncio
    async def test_markdown_fenced_json(self):
        """Should handle JSON wrapped in markdown code fences."""
        fenced = f"```json\n{VALID_AI_RESPONSE}\n```"
        provider = MockProvider(response_text=fenced)
        analyzer = AIAnalyzer(provider=provider)
        products = [make_product_result("123")]

        insights = await analyzer.analyze_products(products, "macrame")

        assert len(insights) >= 1
        assert insights[0].error is False

    @pytest.mark.asyncio
    async def test_provider_error_fallback(self):
        """Should return fallback insights when provider raises an error."""
        provider = MockProvider(raise_error=True)
        analyzer = AIAnalyzer(provider=provider)
        products = [make_product_result("123")]

        insights = await analyzer.analyze_products(products, "macrame")

        assert len(insights) == 1
        assert insights[0].error is True


class TestParseInsights:
    def test_invalid_saturation_level_defaults(self):
        """Should default invalid saturation_level to 'medium'."""
        provider = MockProvider()
        analyzer = AIAnalyzer(provider=provider)

        response = json.dumps([
            {
                "listing_id": "123",
                "summary": "Test",
                "winning_tags": ["tag1"],
                "suggested_price_range": "10-20 USD",
                "saturation_level": "INVALID",
                "recommendation": "Test rec",
            }
        ])
        products = [make_product_result("123")]
        insights = analyzer._parse_insights(response, products)

        assert len(insights) == 1
        assert insights[0].saturation_level == "medium"

    def test_single_object_wrapped_in_array(self):
        """Should handle response that's a single object (not array)."""
        provider = MockProvider()
        analyzer = AIAnalyzer(provider=provider)

        response = json.dumps({
            "listing_id": "123",
            "summary": "Test summary",
            "winning_tags": ["tag1", "tag2"],
            "suggested_price_range": "10-20 USD",
            "saturation_level": "low",
            "recommendation": "Test recommendation",
        })
        products = [make_product_result("123")]
        insights = analyzer._parse_insights(response, products)

        assert len(insights) == 1
        assert insights[0].listing_id == "123"
        assert insights[0].saturation_level == "low"


class TestProviderFactory:
    def test_unknown_provider_raises(self):
        """Should raise ValueError for unknown provider names."""
        from ai_analyzer import create_ai_provider
        with pytest.raises(ValueError, match="Unknown AI provider"):
            create_ai_provider("unknown_provider")

    def test_anthropic_requires_key(self):
        """Should raise ValueError if ANTHROPIC_API_KEY is missing."""
        from ai_analyzer import create_ai_provider
        with patch.dict(os.environ, {"ANTHROPIC_API_KEY": ""}, clear=False):
            with pytest.raises(ValueError, match="ANTHROPIC_API_KEY"):
                create_ai_provider("anthropic")

    def test_openrouter_requires_key(self):
        """Should raise ValueError if OPENROUTER_API_KEY is missing."""
        from ai_analyzer import create_ai_provider
        with patch.dict(os.environ, {"OPENROUTER_API_KEY": ""}, clear=False):
            with pytest.raises(ValueError, match="OPENROUTER_API_KEY"):
                create_ai_provider("openrouter")
