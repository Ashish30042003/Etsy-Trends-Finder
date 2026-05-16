"""
Playwright-based scraper for Etsy search results.
Used as a fallback when the Etsy API returns fewer than 10 results.
"""

import asyncio
import logging
import random
from typing import Any

from models import EtsyListing

logger = logging.getLogger(__name__)


class ScrapingError(Exception):
    """Custom exception for scraping failures."""
    pass


class PlaywrightScraper:
    """Async Playwright scraper for Etsy product data."""

    def __init__(self):
        self.browser = None
        self.context = None

    async def _ensure_browser(self) -> None:
        """Initialize Playwright browser if not already running."""
        if self.browser is None:
            try:
                from playwright.async_api import async_playwright
                self._playwright = await async_playwright().start()
                self.browser = await self._playwright.chromium.launch(
                    headless=True,
                    args=[
                        "--no-sandbox",
                        "--disable-setuid-sandbox",
                        "--disable-dev-shm-usage",
                    ],
                )
                self.context = await self.browser.new_context(
                    user_agent=(
                        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                        "AppleWebKit/537.36 (KHTML, like Gecko) "
                        "Chrome/120.0.0.0 Safari/537.36"
                    ),
                    viewport={"width": 1920, "height": 1080},
                )
                logger.info("Playwright browser initialized successfully")
            except ImportError:
                logger.error("Playwright is not installed. Run: pip install playwright && playwright install chromium")
                raise ScrapingError("Playwright is not available")
            except Exception as e:
                logger.error("Failed to initialize Playwright browser: %s", str(e))
                raise ScrapingError(f"Browser initialization failed: {str(e)}")

    async def close(self) -> None:
        """Close the browser and Playwright instance."""
        try:
            if self.context:
                await self.context.close()
            if self.browser:
                await self.browser.close()
            if hasattr(self, "_playwright") and self._playwright:
                await self._playwright.stop()
            logger.info("Playwright browser closed")
        except Exception as e:
            logger.warning("Error closing Playwright: %s", str(e))

    async def _handle_cookie_consent(self, page: Any) -> None:
        """Dismiss cookie consent popups if they appear."""
        consent_selectors = [
            'button[data-gdpr-single-choice-accept="true"]',
            'button:has-text("Accept")',
            'button:has-text("Accept All")',
            'button:has-text("Accept Cookies")',
            '[data-testid="cookie-consent-accept"]',
            ".cookie-consent-accept",
        ]
        for selector in consent_selectors:
            try:
                element = page.locator(selector).first
                if await element.is_visible(timeout=2000):
                    await element.click()
                    logger.info("Dismissed cookie consent popup")
                    await asyncio.sleep(0.5)
                    return
            except Exception:
                continue

    async def scrape_bestsellers(
        self, keyword: str, limit: int = 20
    ) -> list[EtsyListing]:
        """
        Scrape Etsy search results for the given keyword.

        Args:
            keyword: Search term to query on Etsy.
            limit: Maximum number of listings to extract.

        Returns:
            List of EtsyListing objects scraped from the page.
        """
        logger.info("Scraping Etsy for '%s' (limit=%d)", keyword, limit)
        await self._ensure_browser()

        page = await self.context.new_page()
        listings: list[EtsyListing] = []

        try:
            search_url = (
                f"https://www.etsy.com/search?q={keyword.replace(' ', '+')}"
                f"&explicit=1&order=most_relevant"
            )
            logger.info("Navigating to: %s", search_url)

            await page.goto(search_url, wait_until="domcontentloaded", timeout=30000)
            await asyncio.sleep(random.uniform(1.5, 3.5))

            # Handle cookie consent
            await self._handle_cookie_consent(page)

            # Wait for product listings to load
            await page.wait_for_selector(
                '[data-search-results] .wt-grid__item-xs-6, .search-listing-card, [data-logger-id="search_listings"]',
                timeout=15000,
            )

            # Extract listing data from the page
            raw_listings = await page.evaluate("""
                () => {
                    const items = [];
                    const cards = document.querySelectorAll(
                        '[data-search-results] .wt-grid__item-xs-6, ' +
                        '.search-listing-card, ' +
                        '[data-logger-id="search_listings"] > div'
                    );

                    for (const card of cards) {
                        try {
                            // Title
                            const titleEl = card.querySelector(
                                'h3, .v2-listing-card__title, [data-listing-card-title]'
                            );
                            const title = titleEl ? titleEl.textContent.trim() : '';
                            if (!title) continue;

                            // Price
                            const priceEl = card.querySelector(
                                '.currency-value, .lc-price .wt-text-title-01, span.currency-value'
                            );
                            const priceText = priceEl ? priceEl.textContent.trim() : '0';
                            const price = parseFloat(priceText.replace(/[^0-9.]/g, '')) || 0;

                            // URL and listing ID
                            const linkEl = card.querySelector('a[href*="/listing/"]');
                            const url = linkEl ? linkEl.href : '';
                            const listingIdMatch = url.match(/listing\\/(\\d+)/);
                            const listingId = listingIdMatch ? listingIdMatch[1] : '';

                            // Shop name
                            const shopEl = card.querySelector(
                                '.v2-listing-card__shop, .wt-text-caption, [data-listing-card-shop-name]'
                            );
                            const shopName = shopEl ? shopEl.textContent.trim() : '';

                            // Reviews count
                            const reviewEl = card.querySelector(
                                '.wt-text-body-01 span, .wt-screen-reader-only'
                            );
                            let numReviews = 0;
                            if (reviewEl) {
                                const reviewMatch = reviewEl.textContent.match(/(\\d[\\d,]*)/);
                                if (reviewMatch) {
                                    numReviews = parseInt(reviewMatch[1].replace(/,/g, ''), 10);
                                }
                            }

                            // Badges (Bestseller, Star Seller)
                            const badgeEl = card.querySelector(
                                '.wt-badge, [data-appears-component-name="bestseller_badge"]'
                            );
                            const badge = badgeEl ? badgeEl.textContent.trim() : '';

                            // Favorites
                            const favEl = card.querySelector('[data-favorite-count]');
                            const numFavorers = favEl
                                ? parseInt(favEl.getAttribute('data-favorite-count') || '0', 10)
                                : 0;

                            items.push({
                                listing_id: listingId,
                                title,
                                price,
                                url,
                                shop_name: shopName,
                                num_reviews: numReviews,
                                num_favorers: numFavorers,
                                badge,
                            });
                        } catch (e) {
                            // Skip individual card parse errors
                            continue;
                        }
                    }
                    return items;
                }
            """)

            for item in raw_listings[:limit]:
                try:
                    listing = EtsyListing(
                        listing_id=str(item.get("listing_id", "")),
                        title=item.get("title", ""),
                        description="",
                        price=float(item.get("price", 0)),
                        currency="USD",
                        quantity=0,
                        tags=[],
                        num_favorers=item.get("num_favorers", 0),
                        views=0,
                        url=item.get("url", ""),
                        shop_name=item.get("shop_name", ""),
                        created_timestamp=0,
                        taxonomy_id=0,
                        num_reviews=item.get("num_reviews", 0),
                        badge=item.get("badge", ""),
                    )
                    listings.append(listing)
                except (ValueError, TypeError) as e:
                    logger.warning("Failed to parse scraped listing: %s", str(e))
                    continue

                # Rate limiting between processing
                if len(listings) < limit:
                    await asyncio.sleep(random.uniform(0.1, 0.3))

            logger.info("Scraped %d listings for '%s'", len(listings), keyword)

        except asyncio.TimeoutError:
            logger.error("Timeout scraping Etsy for '%s'", keyword)
        except Exception as e:
            logger.error("Error scraping Etsy for '%s': %s", keyword, str(e))
        finally:
            await page.close()

        return listings
