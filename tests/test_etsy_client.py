"""
Tests for the EtsyClient class.
Mocks httpx responses to test search, error handling, and retry logic.
"""

import sys
import os
import json
import pytest
import httpx

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "backend"))

from etsy_client import EtsyClient, EtsyAPIError


# ── Mock Response Data ───────────────────────────────────────────────────────

MOCK_LISTING = {
    "listing_id": 123456789,
    "title": "Handmade Macramé Wall Hanging",
    "description": "Beautiful handmade wall hanging for your home",
    "price": {"amount": 4500, "divisor": 100, "currency_code": "USD"},
    "quantity": 5,
    "tags": ["macrame", "wall hanging", "handmade", "boho", "decor"],
    "num_favorers": 250,
    "views": 3500,
    "url": "https://www.etsy.com/listing/123456789",
    "shop_name": "BohoCreations",
    "created_timestamp": 1700000000,
    "taxonomy_id": 1234,
    "images": [{"url_570xN": "https://example.com/image.jpg"}],
    "shop": {"shop_name": "BohoCreations"},
}

MOCK_SEARCH_RESPONSE = {
    "count": 2,
    "results": [
        MOCK_LISTING,
        {
            **MOCK_LISTING,
            "listing_id": 987654321,
            "title": "Custom Macramé Plant Hanger",
            "num_favorers": 150,
            "views": 2000,
        },
    ],
}


# ── Fixtures ─────────────────────────────────────────────────────────────────

@pytest.fixture
def client():
    return EtsyClient(api_key="test_api_key")


# ── Tests ────────────────────────────────────────────────────────────────────

class TestEtsyClientInit:
    def test_requires_api_key(self):
        """Should raise ValueError if no API key is provided."""
        with pytest.raises(ValueError, match="Etsy API key is required"):
            EtsyClient(api_key="")

    def test_initializes_with_key(self):
        """Should initialize successfully with a valid API key."""
        client = EtsyClient(api_key="valid_key")
        assert client.api_key == "valid_key"
        assert client.max_retries == 3


class TestSearchListings:
    @pytest.mark.asyncio
    async def test_successful_search(self, client, monkeypatch):
        """Should return list of EtsyListing objects on successful response."""
        async def mock_request(self, method, url, **kwargs):
            return httpx.Response(
                status_code=200,
                json=MOCK_SEARCH_RESPONSE,
                request=httpx.Request(method, url),
            )

        monkeypatch.setattr(httpx.AsyncClient, "request", mock_request)
        listings = await client.search_listings("macrame", limit=20)

        assert len(listings) == 2
        assert listings[0].listing_id == "123456789"
        assert listings[0].title == "Handmade Macramé Wall Hanging"
        assert listings[0].price == 45.0
        assert "macrame" in listings[0].tags

    @pytest.mark.asyncio
    async def test_empty_results(self, client, monkeypatch):
        """Should return empty list when no results found."""
        async def mock_request(self, method, url, **kwargs):
            return httpx.Response(
                status_code=200,
                json={"count": 0, "results": []},
                request=httpx.Request(method, url),
            )

        monkeypatch.setattr(httpx.AsyncClient, "request", mock_request)
        listings = await client.search_listings("zzzznonexistent")

        assert len(listings) == 0

    @pytest.mark.asyncio
    async def test_api_error_raises_exception(self, client, monkeypatch):
        """Should raise EtsyAPIError on non-200 responses (not 429)."""
        async def mock_request(self, method, url, **kwargs):
            return httpx.Response(
                status_code=403,
                text="Forbidden",
                request=httpx.Request(method, url),
            )

        monkeypatch.setattr(httpx.AsyncClient, "request", mock_request)

        with pytest.raises(EtsyAPIError) as exc_info:
            await client.search_listings("macrame")
        assert exc_info.value.status_code == 403

    @pytest.mark.asyncio
    async def test_malformed_listing_skipped(self, client, monkeypatch):
        """Should skip listings that fail to parse without crashing."""
        malformed_response = {
            "count": 2,
            "results": [
                MOCK_LISTING,
                {"listing_id": "bad", "price": "not_a_dict"},  # malformed
            ],
        }

        async def mock_request(self, method, url, **kwargs):
            return httpx.Response(
                status_code=200,
                json=malformed_response,
                request=httpx.Request(method, url),
            )

        monkeypatch.setattr(httpx.AsyncClient, "request", mock_request)
        listings = await client.search_listings("macrame")

        # Should get at least the valid listing
        assert len(listings) >= 1
        assert listings[0].listing_id == "123456789"


class TestRetryLogic:
    @pytest.mark.asyncio
    async def test_retries_on_429(self, client, monkeypatch):
        """Should retry on 429 and eventually raise if all retries exhausted."""
        call_count = 0

        async def mock_request(self, method, url, **kwargs):
            nonlocal call_count
            call_count += 1
            return httpx.Response(
                status_code=429,
                text="Rate limited",
                request=httpx.Request(method, url),
            )

        monkeypatch.setattr(httpx.AsyncClient, "request", mock_request)
        client.base_delay = 0.01  # Speed up retries for testing

        with pytest.raises(EtsyAPIError) as exc_info:
            await client.search_listings("macrame")

        assert call_count == client.max_retries
        assert exc_info.value.status_code == 503

    @pytest.mark.asyncio
    async def test_succeeds_after_retry(self, client, monkeypatch):
        """Should succeed if a retry returns 200."""
        call_count = 0

        async def mock_request(self, method, url, **kwargs):
            nonlocal call_count
            call_count += 1
            if call_count < 2:
                return httpx.Response(
                    status_code=429,
                    text="Rate limited",
                    request=httpx.Request(method, url),
                )
            return httpx.Response(
                status_code=200,
                json=MOCK_SEARCH_RESPONSE,
                request=httpx.Request(method, url),
            )

        monkeypatch.setattr(httpx.AsyncClient, "request", mock_request)
        client.base_delay = 0.01

        listings = await client.search_listings("macrame")
        assert len(listings) == 2
        assert call_count == 2
