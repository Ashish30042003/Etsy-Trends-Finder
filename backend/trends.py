"""
Google Trends client for the Etsy Trending Product Finder.
Fetches interest-over-time data and related queries using pytrends.
"""

import asyncio
import logging
from concurrent.futures import ThreadPoolExecutor
from typing import Optional

from models import TrendData

logger = logging.getLogger(__name__)

# Thread pool for running synchronous pytrends calls
_executor = ThreadPoolExecutor(max_workers=3)


class TrendsError(Exception):
    """Custom exception for Google Trends errors."""
    pass


class TrendsClient:
    """Client for fetching Google Trends data via pytrends."""

    def __init__(self):
        self.max_retries = 3
        self.base_delay = 2.0

    def _build_pytrends(self):
        """Create a new pytrends TrendReq instance."""
        from pytrends.request import TrendReq
        return TrendReq(
            hl="en-US",
            tz=360,
            timeout=(10, 30),
            retries=2,
            backoff_factor=0.5,
        )

    def _fetch_interest_sync(self, keyword: str, timeframe: str) -> dict:
        """
        Synchronous helper to fetch interest over time data.
        Called inside a thread pool because pytrends is blocking.
        """
        pytrends = self._build_pytrends()
        pytrends.build_payload(
            kw_list=[keyword],
            timeframe=timeframe,
            geo="",
            gprop="",
        )

        # Interest over time
        interest_df = pytrends.interest_over_time()
        interest_values: list[float] = []
        if interest_df is not None and not interest_df.empty and keyword in interest_df.columns:
            interest_values = interest_df[keyword].tolist()

        # Related queries
        related = pytrends.related_queries()
        related_queries: list[str] = []
        if related and keyword in related:
            rising = related[keyword].get("rising")
            if rising is not None and not rising.empty:
                related_queries = rising["query"].tolist()[:10]
            elif related[keyword].get("top") is not None and not related[keyword]["top"].empty:
                related_queries = related[keyword]["top"]["query"].tolist()[:10]

        return {
            "interest_values": interest_values,
            "related_queries": related_queries,
        }

    @staticmethod
    def _determine_direction(interest_values: list[float]) -> str:
        """
        Determine trend direction based on interest over time values.

        Rules:
        - "rising" if last 4 weeks avg > first 4 weeks avg by 15%+
        - "declining" if last 4 weeks avg < first 4 weeks avg by 15%+
        - "stable" otherwise
        """
        if len(interest_values) < 8:
            return "stable"

        first_4_weeks = interest_values[:4]
        last_4_weeks = interest_values[-4:]

        first_avg = sum(first_4_weeks) / len(first_4_weeks) if first_4_weeks else 0
        last_avg = sum(last_4_weeks) / len(last_4_weeks) if last_4_weeks else 0

        if first_avg == 0:
            return "rising" if last_avg > 0 else "stable"

        change_pct = (last_avg - first_avg) / first_avg

        if change_pct >= 0.15:
            return "rising"
        elif change_pct <= -0.15:
            return "declining"
        else:
            return "stable"

    async def get_trend_data(
        self, keyword: str, timeframe: str = "today 3-m"
    ) -> TrendData:
        """
        Fetch Google Trends data for a keyword.

        Args:
            keyword: The search keyword to analyze.
            timeframe: Pytrends timeframe string (default: last 3 months).

        Returns:
            TrendData with interest over time, related queries, and direction.
        """
        logger.info("Fetching Google Trends data for '%s' (timeframe=%s)", keyword, timeframe)

        last_exception: Optional[Exception] = None

        for attempt in range(self.max_retries):
            try:
                loop = asyncio.get_event_loop()
                result = await loop.run_in_executor(
                    _executor, self._fetch_interest_sync, keyword, timeframe
                )

                interest_values = result["interest_values"]
                related_queries = result["related_queries"]
                direction = self._determine_direction(interest_values)

                # Convert interest values to floats
                interest_floats = [float(v) for v in interest_values]

                trend_data = TrendData(
                    keyword=keyword,
                    interest_over_time=interest_floats,
                    related_queries=related_queries,
                    trend_direction=direction,
                )

                logger.info(
                    "Trend data for '%s': direction=%s, %d data points, %d related queries",
                    keyword, direction, len(interest_floats), len(related_queries),
                )
                return trend_data

            except Exception as e:
                last_exception = e
                delay = self.base_delay * (2 ** attempt)
                logger.warning(
                    "Google Trends error for '%s' (attempt %d/%d): %s. Retrying in %.1fs",
                    keyword, attempt + 1, self.max_retries, str(e), delay,
                )
                await asyncio.sleep(delay)

        logger.error(
            "Failed to fetch Google Trends data for '%s' after %d attempts: %s",
            keyword, self.max_retries, str(last_exception),
        )

        # Return empty trend data instead of crashing
        return TrendData(
            keyword=keyword,
            interest_over_time=[],
            related_queries=[],
            trend_direction="stable",
        )

    async def get_related_keywords(self, keyword: str) -> list[str]:
        """
        Get top 10 rising related queries for a keyword.

        Args:
            keyword: The search keyword.

        Returns:
            List of related keyword strings.
        """
        trend_data = await self.get_trend_data(keyword, timeframe="today 3-m")
        return trend_data.related_queries[:10]
