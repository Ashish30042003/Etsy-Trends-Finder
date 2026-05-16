"""
Etsy API client for the Etsy Trending Product Finder.
Uses Etsy Open API v3 to search for active listings and fetch shop stats.
"""

import asyncio
import logging
from typing import Any, Optional

import httpx

from models import EtsyListing

logger = logging.getLogger(__name__)

ETSY_API_BASE = "https://openapi.etsy.com/v3/application"


class EtsyAPIError(Exception):
    """Custom exception for Etsy API errors."""

    def __init__(self, status_code: int, message: str, detail: str = ""):
        self.status_code = status_code
        self.message = message
        self.detail = detail
        super().__init__(f"Etsy API Error {status_code}: {message}")


class EtsyClient:
    """Async client for the Etsy Open API v3."""

    def __init__(self, api_key: str):
        if not api_key:
            raise ValueError("Etsy API key is required")
        self.api_key = api_key
        self.client = httpx.AsyncClient(
            base_url=ETSY_API_BASE,
            headers={
                "x-api-key": self.api_key,
                "Accept": "application/json",
            },
            timeout=30.0,
        )
        self.max_retries = 3
        self.base_delay = 1.0

    async def close(self) -> None:
        """Close the HTTP client."""
        await self.client.aclose()

    async def _request_with_retry(
        self, method: str, url: str, **kwargs: Any
    ) -> dict:
        """
        Make an HTTP request with exponential backoff retry on rate limits.
        """
        last_exception: Optional[Exception] = None

        for attempt in range(self.max_retries):
            try:
                response = await self.client.request(method, url, **kwargs)

                if response.status_code == 200:
                    return response.json()

                if response.status_code == 429:
                    delay = self.base_delay * (2 ** attempt)
                    logger.warning(
                        "Etsy API rate limited (429). Retrying in %.1fs (attempt %d/%d)",
                        delay, attempt + 1, self.max_retries,
                    )
                    await asyncio.sleep(delay)
                    continue

                error_body = response.text
                logger.error(
                    "Etsy API error %d on %s: %s",
                    response.status_code, url, error_body,
                )
                raise EtsyAPIError(
                    status_code=response.status_code,
                    message=f"Request to {url} failed",
                    detail=error_body,
                )

            except httpx.TimeoutException as e:
                delay = self.base_delay * (2 ** attempt)
                logger.warning(
                    "Etsy API timeout on %s. Retrying in %.1fs (attempt %d/%d)",
                    url, delay, attempt + 1, self.max_retries,
                )
                last_exception = e
                await asyncio.sleep(delay)

            except httpx.HTTPError as e:
                logger.error("HTTP error on %s: %s", url, str(e))
                last_exception = e
                break

        raise EtsyAPIError(
            status_code=503,
            message="Max retries exceeded for Etsy API",
            detail=str(last_exception) if last_exception else "Unknown error",
        )

    async def search_listings(
        self,
        keyword: str,
        limit: int = 20,
        sort_on: str = "score",
        offset: int = 0,
    ) -> list[EtsyListing]:
        """
        Search for active Etsy listings using the given keyword.

        Args:
            keyword: Search term to query Etsy with.
            limit: Maximum number of listings to return (1–100).
            sort_on: Sort field — 'score', 'created', 'price', etc.
            offset: Pagination offset.

        Returns:
            List of EtsyListing objects.

        Raises:
            EtsyAPIError: If the API request fails after retries.
        """
        logger.info("Searching Etsy for '%s' (limit=%d, sort=%s)", keyword, limit, sort_on)

        params = {
            "keywords": keyword,
            "limit": min(limit, 100),
            "offset": offset,
            "sort_on": sort_on,
            "sort_order": "desc",
        }

        data = await self._request_with_retry("GET", "/listings/active", params=params)

        results = data.get("results", [])
        listings: list[EtsyListing] = []

        for item in results:
            try:
                # Extract the first image URL if available
                image_url = ""
                images = item.get("images", []) or item.get("Images", [])
                if images and len(images) > 0:
                    image_url = images[0].get("url_570xN", "") or images[0].get("url_fullxfull", "")

                # Extract shop name
                shop_name = ""
                shop = item.get("shop", {}) or item.get("Shop", {})
                if shop:
                    shop_name = shop.get("shop_name", "")

                listing = EtsyListing(
                    listing_id=str(item.get("listing_id", "")),
                    title=item.get("title", ""),
                    description=item.get("description", "")[:500],
                    price=float(item.get("price", {}).get("amount", 0)) / 100
                    if isinstance(item.get("price"), dict)
                    else float(item.get("price", 0)),
                    currency=item.get("price", {}).get("currency_code", "USD")
                    if isinstance(item.get("price"), dict)
                    else "USD",
                    quantity=item.get("quantity", 0),
                    tags=item.get("tags", []) or [],
                    num_favorers=item.get("num_favorers", 0),
                    views=item.get("views", 0),
                    url=item.get("url", f"https://www.etsy.com/listing/{item.get('listing_id', '')}"),
                    shop_name=shop_name,
                    created_timestamp=item.get("created_timestamp", 0),
                    taxonomy_id=item.get("taxonomy_id", 0),
                    image_url=image_url,
                )
                listings.append(listing)

            except (ValueError, TypeError, KeyError) as e:
                logger.warning(
                    "Failed to parse listing %s: %s",
                    item.get("listing_id", "unknown"), str(e),
                )
                continue

        logger.info("Found %d valid listings for '%s'", len(listings), keyword)
        return listings

    async def get_shop_stats(self, shop_id: str) -> dict:
        """
        Fetch shop statistics including review count and total sales.

        Args:
            shop_id: The Etsy shop ID.

        Returns:
            Dict with shop stats: review_count, sales_count, shop_name, etc.

        Raises:
            EtsyAPIError: If the API request fails.
        """
        logger.info("Fetching shop stats for shop_id=%s", shop_id)

        data = await self._request_with_retry("GET", f"/shops/{shop_id}")

        return {
            "shop_id": data.get("shop_id", shop_id),
            "shop_name": data.get("shop_name", ""),
            "review_count": data.get("review_count", 0),
            "sales_count": data.get("transaction_sold_count", 0),
            "listing_active_count": data.get("listing_active_count", 0),
            "accepts_custom_requests": data.get("accepts_custom_requests", False),
            "created_timestamp": data.get("create_date", 0),
        }

    async def get_listing_images(self, listing_id: str) -> list[str]:
        """
        Fetch image URLs for a specific listing.

        Args:
            listing_id: The Etsy listing ID.

        Returns:
            List of image URLs.
        """
        try:
            data = await self._request_with_retry(
                "GET", f"/listings/{listing_id}/images"
            )
            results = data.get("results", [])
            return [
                img.get("url_570xN", "") or img.get("url_fullxfull", "")
                for img in results
                if img.get("url_570xN") or img.get("url_fullxfull")
            ]
        except EtsyAPIError as e:
            logger.warning("Failed to fetch images for listing %s: %s", listing_id, str(e))
            return []
