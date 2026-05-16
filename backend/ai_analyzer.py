"""
AI-powered product analyzer for the Etsy Trending Product Finder.
Supports three AI providers: Anthropic (direct), OpenRouter, and Amazon Bedrock.
"""

import json
import logging
import os
from typing import Optional

from models import AIInsight, ProductResult

logger = logging.getLogger(__name__)

# AI prompt template
AI_PROMPT_TEMPLATE = """You are an expert Etsy market analyst. Analyze these top-ranked Etsy products for the \
search keyword: "{keyword}".

For each product, provide insights in valid JSON array format. Return ONLY the JSON array, \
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
}}"""


class AIAnalysisError(Exception):
    """Custom exception for AI analysis failures."""
    pass


# ── Provider Implementations ────────────────────────────────────────────────


class AnthropicProvider:
    """Direct Anthropic API provider."""

    def __init__(self, api_key: str, model: str = "claude-sonnet-4-20250514"):
        import anthropic
        self.client = anthropic.AsyncAnthropic(api_key=api_key)
        self.model = model
        self.name = "Anthropic"

    async def generate(self, prompt: str) -> str:
        import anthropic

        try:
            message = await self.client.messages.create(
                model=self.model,
                max_tokens=2000,
                messages=[{"role": "user", "content": prompt}],
            )
            text = ""
            for block in message.content:
                if hasattr(block, "text"):
                    text += block.text
            return text

        except anthropic.APIConnectionError as e:
            logger.error("Anthropic connection error: %s", str(e))
            raise AIAnalysisError(f"Anthropic connection error: {e}") from e
        except anthropic.RateLimitError as e:
            logger.error("Anthropic rate limit: %s", str(e))
            raise AIAnalysisError(f"Anthropic rate limit: {e}") from e
        except anthropic.APIStatusError as e:
            logger.error("Anthropic API error %d: %s", e.status_code, str(e))
            raise AIAnalysisError(f"Anthropic API error: {e}") from e


class OpenRouterProvider:
    """OpenRouter API provider (OpenAI-compatible)."""

    def __init__(self, api_key: str, model: str = "anthropic/claude-sonnet-4-20250514"):
        import httpx
        self.api_key = api_key
        self.model = model
        self.name = "OpenRouter"
        self.client = httpx.AsyncClient(
            base_url="https://openrouter.ai/api/v1",
            headers={
                "Authorization": f"Bearer {api_key}",
                "Content-Type": "application/json",
                "HTTP-Referer": "https://etsy-trend-finder.local",
                "X-Title": "Etsy Trend Finder",
            },
            timeout=120.0,
        )

    async def generate(self, prompt: str) -> str:
        try:
            response = await self.client.post(
                "/chat/completions",
                json={
                    "model": self.model,
                    "max_tokens": 2000,
                    "messages": [{"role": "user", "content": prompt}],
                },
            )

            if response.status_code == 429:
                logger.error("OpenRouter rate limited")
                raise AIAnalysisError("OpenRouter rate limited")

            if response.status_code != 200:
                logger.error("OpenRouter error %d: %s", response.status_code, response.text)
                raise AIAnalysisError(f"OpenRouter error {response.status_code}: {response.text}")

            data = response.json()
            choices = data.get("choices", [])
            if not choices:
                raise AIAnalysisError("OpenRouter returned empty choices")

            return choices[0].get("message", {}).get("content", "")

        except AIAnalysisError:
            raise
        except Exception as e:
            logger.error("OpenRouter request failed: %s", str(e))
            raise AIAnalysisError(f"OpenRouter request failed: {e}") from e


class BedrockProvider:
    """Amazon Bedrock API provider."""

    def __init__(
        self,
        model_id: str = "anthropic.claude-sonnet-4-20250514-v1:0",
        region: str = "us-east-1",
        aws_access_key_id: Optional[str] = None,
        aws_secret_access_key: Optional[str] = None,
    ):
        import boto3

        session_kwargs: dict = {"region_name": region}
        if aws_access_key_id and aws_secret_access_key:
            session_kwargs["aws_access_key_id"] = aws_access_key_id
            session_kwargs["aws_secret_access_key"] = aws_secret_access_key

        session = boto3.Session(**session_kwargs)
        self.client = session.client("bedrock-runtime")
        self.model_id = model_id
        self.name = "Bedrock"

    async def generate(self, prompt: str) -> str:
        import asyncio
        from concurrent.futures import ThreadPoolExecutor

        executor = ThreadPoolExecutor(max_workers=1)

        try:
            loop = asyncio.get_event_loop()
            response = await loop.run_in_executor(
                executor, self._invoke_sync, prompt
            )
            return response
        except AIAnalysisError:
            raise
        except Exception as e:
            logger.error("Bedrock request failed: %s", str(e))
            raise AIAnalysisError(f"Bedrock request failed: {e}") from e

    def _invoke_sync(self, prompt: str) -> str:
        """Synchronous Bedrock invocation (called inside thread pool)."""
        try:
            body = json.dumps({
                "anthropic_version": "bedrock-2023-10-16",
                "max_tokens": 2000,
                "messages": [{"role": "user", "content": prompt}],
            })

            response = self.client.invoke_model(
                modelId=self.model_id,
                contentType="application/json",
                accept="application/json",
                body=body,
            )

            result = json.loads(response["body"].read())
            content = result.get("content", [])
            text = ""
            for block in content:
                if block.get("type") == "text":
                    text += block.get("text", "")
            return text

        except self.client.exceptions.ThrottlingException as e:
            logger.error("Bedrock throttled: %s", str(e))
            raise AIAnalysisError(f"Bedrock throttled: {e}") from e
        except self.client.exceptions.ModelTimeoutException as e:
            logger.error("Bedrock timeout: %s", str(e))
            raise AIAnalysisError(f"Bedrock timeout: {e}") from e
        except Exception as e:
            raise AIAnalysisError(f"Bedrock invocation error: {e}") from e


# ── Factory ─────────────────────────────────────────────────────────────────


def create_ai_provider(provider_name: str = "anthropic"):
    """
    Factory function to create the appropriate AI provider.

    Args:
        provider_name: One of "anthropic", "openrouter", or "bedrock".

    Returns:
        An AI provider instance with a `generate(prompt) -> str` method.

    Raises:
        ValueError: If the provider is unknown or required keys are missing.
    """
    provider_name = provider_name.lower().strip()

    if provider_name == "anthropic":
        api_key = os.getenv("ANTHROPIC_API_KEY", "")
        if not api_key:
            raise ValueError("ANTHROPIC_API_KEY is required for the Anthropic provider")
        return AnthropicProvider(api_key=api_key)

    elif provider_name == "openrouter":
        api_key = os.getenv("OPENROUTER_API_KEY", "")
        if not api_key:
            raise ValueError("OPENROUTER_API_KEY is required for the OpenRouter provider")
        model = os.getenv("OPENROUTER_MODEL", "anthropic/claude-sonnet-4-20250514")
        return OpenRouterProvider(api_key=api_key, model=model)

    elif provider_name == "bedrock":
        model_id = os.getenv("BEDROCK_MODEL_ID", "anthropic.claude-sonnet-4-20250514-v1:0")
        region = os.getenv("AWS_REGION", "us-east-1")
        access_key = os.getenv("AWS_ACCESS_KEY_ID")
        secret_key = os.getenv("AWS_SECRET_ACCESS_KEY")
        return BedrockProvider(
            model_id=model_id,
            region=region,
            aws_access_key_id=access_key,
            aws_secret_access_key=secret_key,
        )

    else:
        raise ValueError(
            f"Unknown AI provider: '{provider_name}'. "
            f"Supported: 'anthropic', 'openrouter', 'bedrock'"
        )


# ── Main Analyzer ───────────────────────────────────────────────────────────


class AIAnalyzer:
    """AI-powered product analyzer that works with any configured provider."""

    def __init__(self, provider=None, provider_name: str = "anthropic"):
        """
        Initialize with an explicit provider instance, or create one by name.

        Args:
            provider: A provider object with an async `generate(prompt) -> str` method.
            provider_name: Fallback — create a provider by this name if `provider` is None.
        """
        if provider is not None:
            self.provider = provider
        else:
            self.provider = create_ai_provider(provider_name)

        self.provider_name = getattr(self.provider, "name", provider_name)
        logger.info("AIAnalyzer using provider: %s", self.provider_name)

    async def analyze_products(
        self, products: list[ProductResult], keyword: str
    ) -> list[AIInsight]:
        """
        Generate AI insights for a batch of product results.

        Args:
            products: List of ProductResult objects (listing + score).
            keyword: The search keyword used.

        Returns:
            List of AIInsight objects with market analysis for each product.
        """
        if not products:
            logger.warning("No products to analyze")
            return []

        # Batch top 20 products
        batch = products[:20]
        logger.info(
            "Analyzing %d products for '%s' via %s",
            len(batch), keyword, self.provider_name,
        )

        # Prepare products JSON for the prompt
        products_data = []
        for p in batch:
            products_data.append({
                "listing_id": p.listing.listing_id,
                "title": p.listing.title,
                "price": p.listing.price,
                "currency": p.listing.currency,
                "num_favorers": p.listing.num_favorers,
                "views": p.listing.views,
                "tags": p.listing.tags[:10],
                "shop_name": p.listing.shop_name,
                "trend_score": p.score.trend_score,
                "demand_score": p.score.demand_score,
                "competition_score": p.score.competition_score,
                "opportunity_score": p.score.opportunity_score,
                "badge": p.listing.badge,
            })

        products_json = json.dumps(products_data, indent=2)
        prompt = AI_PROMPT_TEMPLATE.format(keyword=keyword, products_json=products_json)

        try:
            response_text = await self.provider.generate(prompt)
            logger.info("Received AI response (%d chars) from %s", len(response_text), self.provider_name)
            return self._parse_insights(response_text, batch)

        except AIAnalysisError as e:
            logger.warning("AI analysis failed (%s): %s", self.provider_name, str(e))
            return self._generate_fallback_insights(batch)

        except Exception as e:
            logger.error("Unexpected error during AI analysis: %s", str(e))
            return self._generate_fallback_insights(batch)

    def _parse_insights(
        self, response_text: str, products: list[ProductResult]
    ) -> list[AIInsight]:
        """
        Parse the JSON response from the AI into AIInsight objects.
        Handles malformed JSON gracefully by returning fallback insights.
        """
        text = response_text.strip()

        # Remove markdown code fences if present
        if text.startswith("```"):
            lines = text.split("\n")
            text = "\n".join(
                line for line in lines
                if not line.strip().startswith("```")
            ).strip()

        try:
            insights_data = json.loads(text)

            if not isinstance(insights_data, list):
                logger.warning("AI response is not a JSON array, wrapping")
                insights_data = [insights_data]

            insights: list[AIInsight] = []
            for item in insights_data:
                try:
                    sat = item.get("saturation_level", "medium")
                    if sat not in ("low", "medium", "high"):
                        sat = "medium"

                    insight = AIInsight(
                        listing_id=str(item.get("listing_id", "")),
                        summary=item.get("summary", ""),
                        winning_tags=item.get("winning_tags", [])[:5],
                        suggested_price_range=item.get("suggested_price_range", ""),
                        saturation_level=sat,
                        recommendation=item.get("recommendation", ""),
                        error=False,
                    )
                    insights.append(insight)
                except (ValueError, TypeError) as e:
                    logger.warning("Failed to parse insight item: %s", str(e))
                    continue

            logger.info("Parsed %d AI insights successfully", len(insights))
            return insights

        except json.JSONDecodeError as e:
            logger.error("Failed to parse AI response as JSON: %s", str(e))
            logger.debug("Raw response: %s", text[:500])
            return self._generate_fallback_insights(products)

    @staticmethod
    def _generate_fallback_insights(
        products: list[ProductResult],
    ) -> list[AIInsight]:
        """Generate basic fallback insights when AI analysis fails."""
        logger.info("Generating fallback insights for %d products", len(products))

        insights: list[AIInsight] = []
        for p in products:
            score_label = "high" if p.score.opportunity_score >= 70 else (
                "medium" if p.score.opportunity_score >= 40 else "low"
            )
            insight = AIInsight(
                listing_id=p.listing.listing_id,
                summary=f"Opportunity score: {p.score.opportunity_score:.0f}/100. "
                        f"This listing shows {score_label} market potential.",
                winning_tags=p.listing.tags[:5] if p.listing.tags else [],
                suggested_price_range=f"{p.listing.price * 0.8:.2f}-{p.listing.price * 1.2:.2f} USD",
                saturation_level="medium",
                recommendation="Consider analyzing this product further with additional market research.",
                error=True,
            )
            insights.append(insight)
        return insights
