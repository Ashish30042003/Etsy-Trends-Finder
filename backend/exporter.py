"""
Data exporter for the Etsy Trending Product Finder.
Generates CSV and JSON exports from product results.
"""

import io
import json
import logging
from datetime import datetime

import pandas as pd

from models import ProductResult, SearchResponse

logger = logging.getLogger(__name__)


class ExportError(Exception):
    """Custom exception for export failures."""
    pass


class Exporter:
    """Exports product results to CSV and JSON formats."""

    @staticmethod
    def _results_to_flat_dicts(results: list[ProductResult]) -> list[dict]:
        """Flatten ProductResult objects into dictionaries for export."""
        rows = []
        for r in results:
            row = {
                "listing_id": r.listing.listing_id,
                "title": r.listing.title,
                "shop_name": r.listing.shop_name,
                "price": r.listing.price,
                "currency": r.listing.currency,
                "num_favorers": r.listing.num_favorers,
                "views": r.listing.views,
                "quantity": r.listing.quantity,
                "tags": ", ".join(r.listing.tags),
                "url": r.listing.url,
                "badge": r.listing.badge,
                "trend_score": r.score.trend_score,
                "demand_score": r.score.demand_score,
                "competition_score": r.score.competition_score,
                "opportunity_score": r.score.opportunity_score,
                "composite_score": r.score.composite_score,
            }

            # Add AI insight fields if available
            if r.insight:
                row["ai_summary"] = r.insight.summary
                row["winning_tags"] = ", ".join(r.insight.winning_tags)
                row["suggested_price_range"] = r.insight.suggested_price_range
                row["saturation_level"] = r.insight.saturation_level
                row["recommendation"] = r.insight.recommendation
            else:
                row["ai_summary"] = ""
                row["winning_tags"] = ""
                row["suggested_price_range"] = ""
                row["saturation_level"] = ""
                row["recommendation"] = ""

            rows.append(row)

        return rows

    def export_csv(self, response: SearchResponse) -> bytes:
        """
        Export search results as CSV.

        Args:
            response: The complete SearchResponse to export.

        Returns:
            CSV file content as bytes.

        Raises:
            ExportError: If CSV generation fails.
        """
        try:
            rows = self._results_to_flat_dicts(response.results)

            if not rows:
                logger.warning("No results to export as CSV")
                return b"No results found"

            df = pd.DataFrame(rows)

            # Order columns logically
            column_order = [
                "listing_id", "title", "shop_name", "price", "currency",
                "num_favorers", "views", "quantity", "tags", "url", "badge",
                "trend_score", "demand_score", "competition_score",
                "opportunity_score", "composite_score",
                "ai_summary", "winning_tags", "suggested_price_range",
                "saturation_level", "recommendation",
            ]
            existing_cols = [c for c in column_order if c in df.columns]
            df = df[existing_cols]

            buffer = io.StringIO()
            df.to_csv(buffer, index=False, encoding="utf-8")
            csv_bytes = buffer.getvalue().encode("utf-8")

            logger.info(
                "Exported %d results to CSV (%d bytes) for keyword '%s'",
                len(rows), len(csv_bytes), response.keyword,
            )
            return csv_bytes

        except Exception as e:
            logger.error("CSV export failed: %s", str(e))
            raise ExportError(f"Failed to generate CSV: {str(e)}") from e

    def export_json(self, response: SearchResponse) -> bytes:
        """
        Export search results as formatted JSON.

        Args:
            response: The complete SearchResponse to export.

        Returns:
            JSON file content as bytes.

        Raises:
            ExportError: If JSON generation fails.
        """
        try:
            export_data = {
                "keyword": response.keyword,
                "generated_at": response.generated_at.isoformat(),
                "total_results": response.total_results,
                "results": self._results_to_flat_dicts(response.results),
            }

            # Add trend data if available
            if response.trend_data:
                export_data["trend_data"] = {
                    "keyword": response.trend_data.keyword,
                    "trend_direction": response.trend_data.trend_direction,
                    "interest_over_time": response.trend_data.interest_over_time,
                    "related_queries": response.trend_data.related_queries,
                }

            json_bytes = json.dumps(
                export_data, indent=2, ensure_ascii=False, default=str
            ).encode("utf-8")

            logger.info(
                "Exported %d results to JSON (%d bytes) for keyword '%s'",
                len(response.results), len(json_bytes), response.keyword,
            )
            return json_bytes

        except Exception as e:
            logger.error("JSON export failed: %s", str(e))
            raise ExportError(f"Failed to generate JSON: {str(e)}") from e
