"""
Scoring engine for the Etsy Trending Product Finder.
Computes trend, demand, competition, and opportunity scores for listings.
"""

import logging
import math
from typing import Optional

from models import EtsyListing, ProductScore, TrendData

logger = logging.getLogger(__name__)


class ScoringEngine:
    """Calculates composite product scores based on multiple signals."""

    @staticmethod
    def trend_score(trend_data: TrendData) -> float:
        """
        Compute a trend score from 0–100.

        Scoring rules:
        - Direction bonus: rising=+30, stable=+15, declining=0
        - Recency: normalize last month avg interest to 0–70 range

        Args:
            trend_data: Google Trends data for the keyword.

        Returns:
            Float score from 0 to 100.
        """
        # Direction bonus
        direction_bonus = {
            "rising": 30.0,
            "stable": 15.0,
            "declining": 0.0,
        }
        bonus = direction_bonus.get(trend_data.trend_direction, 15.0)

        # Recency score: use the last ~4 data points
        interest = trend_data.interest_over_time
        if not interest:
            return min(bonus, 100.0)

        last_month = interest[-4:] if len(interest) >= 4 else interest
        avg_recent = sum(last_month) / len(last_month)

        # Google Trends interest is 0–100, normalize to 0–70 range
        recency_score = (avg_recent / 100.0) * 70.0

        total = bonus + recency_score
        return min(max(round(total, 2), 0.0), 100.0)

    @staticmethod
    def demand_score(listing: EtsyListing) -> float:
        """
        Compute a demand score from 0–100 based on favorers and views.

        Scoring rules:
        - num_favorers normalized (log scale, 1000 favorers = 80 points)
        - views normalized (log scale, 10000 views = 70 points)
        - Cap at 100

        Args:
            listing: An Etsy listing.

        Returns:
            Float score from 0 to 100.
        """
        # Favorers score: log scale, 1000 favorers → 80 points
        if listing.num_favorers > 0:
            favorer_score = (math.log10(listing.num_favorers) / math.log10(1000)) * 80.0
        else:
            favorer_score = 0.0

        # Views score: log scale, 10000 views → 70 points
        if listing.views > 0:
            views_score = (math.log10(listing.views) / math.log10(10000)) * 70.0
        else:
            views_score = 0.0

        # Combine: take weighted average (favorers more reliable than views)
        total = (favorer_score * 0.55) + (views_score * 0.45)
        return min(max(round(total, 2), 0.0), 100.0)

    @staticmethod
    def competition_score(listings: list[EtsyListing]) -> float:
        """
        Compute a competition score from 0–100.
        HIGHER score = LESS competition (better for sellers).

        Scoring rules:
        - count listings in result set (more = more competition = lower score)
        - price variance: high variance = fragmented market = opportunity
        - score = 100 - clamp(len(listings) * 2, 0, 60) + price_variance_bonus (0–40)

        Args:
            listings: List of listings from the search results.

        Returns:
            Float score from 0 to 100.
        """
        if not listings:
            return 50.0

        # Listing count penalty
        count_penalty = min(len(listings) * 2, 60)

        # Price variance bonus
        prices = [l.price for l in listings if l.price > 0]
        price_variance_bonus = 0.0

        if len(prices) >= 2:
            mean_price = sum(prices) / len(prices)
            if mean_price > 0:
                variance = sum((p - mean_price) ** 2 for p in prices) / len(prices)
                std_dev = math.sqrt(variance)
                coefficient_of_variation = std_dev / mean_price

                # CV of 1.0+ = max bonus (40 points)
                # CV of 0.0  = no bonus
                price_variance_bonus = min(coefficient_of_variation * 40.0, 40.0)

        score = 100.0 - count_penalty + price_variance_bonus
        return min(max(round(score, 2), 0.0), 100.0)

    @staticmethod
    def opportunity_score(
        trend: float, demand: float, competition: float
    ) -> float:
        """
        Compute a weighted opportunity score from 0–100.

        Weights: trend 35% + demand 30% + competition 35%

        Args:
            trend: Trend score (0–100).
            demand: Demand score (0–100).
            competition: Competition score (0–100).

        Returns:
            Float score from 0 to 100.
        """
        score = (trend * 0.35) + (demand * 0.30) + (competition * 0.35)
        return min(max(round(score, 2), 0.0), 100.0)

    def score_all(
        self,
        listings: list[EtsyListing],
        trend_data: TrendData,
    ) -> list[ProductScore]:
        """
        Score all listings and return sorted by opportunity score (descending).

        Args:
            listings: List of Etsy listings to score.
            trend_data: Google Trends data for the search keyword.

        Returns:
            List of ProductScore objects sorted by opportunity_score DESC.
        """
        logger.info("Scoring %d listings for keyword '%s'", len(listings), trend_data.keyword)

        t_score = self.trend_score(trend_data)
        c_score = self.competition_score(listings)

        scores: list[ProductScore] = []
        for listing in listings:
            d_score = self.demand_score(listing)
            o_score = self.opportunity_score(t_score, d_score, c_score)

            product_score = ProductScore(
                listing_id=listing.listing_id,
                trend_score=t_score,
                demand_score=d_score,
                competition_score=c_score,
                opportunity_score=o_score,
                composite_score=o_score,
            )
            scores.append(product_score)

        # Sort by opportunity score descending
        scores.sort(key=lambda s: s.opportunity_score, reverse=True)

        logger.info(
            "Scoring complete. Top score: %.1f, Bottom score: %.1f",
            scores[0].opportunity_score if scores else 0,
            scores[-1].opportunity_score if scores else 0,
        )
        return scores
