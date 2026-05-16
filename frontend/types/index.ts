/**
 * TypeScript type definitions for the Etsy Trending Product Finder.
 * Mirrors the backend Pydantic models.
 */

// ── Request Types ────────────────────────────────────────────────────────────

export interface SearchRequest {
  keyword: string;
  niche?: string;
  limit?: number;
}

// ── Etsy Listing ─────────────────────────────────────────────────────────────

export interface EtsyListing {
  listing_id: string;
  title: string;
  description: string;
  price: number;
  currency: string;
  quantity: number;
  tags: string[];
  num_favorers: number;
  views: number;
  url: string;
  shop_name: string;
  created_timestamp: number;
  taxonomy_id: number;
  image_url: string;
  num_reviews: number;
  badge: string;
}

// ── Trend Data ───────────────────────────────────────────────────────────────

export interface TrendData {
  keyword: string;
  interest_over_time: number[];
  related_queries: string[];
  trend_direction: "rising" | "stable" | "declining";
}

// ── Product Score ────────────────────────────────────────────────────────────

export interface ProductScore {
  listing_id: string;
  trend_score: number;
  demand_score: number;
  competition_score: number;
  opportunity_score: number;
  composite_score: number;
}

// ── AI Insight ───────────────────────────────────────────────────────────────

export interface AIInsight {
  listing_id: string;
  summary: string;
  winning_tags: string[];
  suggested_price_range: string;
  saturation_level: "low" | "medium" | "high";
  recommendation: string;
  error?: boolean;
}

// ── Combined Result ──────────────────────────────────────────────────────────

export interface ProductResult {
  listing: EtsyListing;
  score: ProductScore;
  insight: AIInsight | null;
}

// ── Search Response ──────────────────────────────────────────────────────────

export interface SearchResponse {
  keyword: string;
  results: ProductResult[];
  trend_data: TrendData | null;
  generated_at: string;
  total_results: number;
  cached: boolean;
}

// ── Search History ───────────────────────────────────────────────────────────

export interface SearchHistoryItem {
  keyword: string;
  result_count: number;
  searched_at: string;
}

export interface SearchHistoryResponse {
  history: SearchHistoryItem[];
}

// ── Error Response ───────────────────────────────────────────────────────────

export interface ErrorResponse {
  error: string;
  detail: string;
}

// ── Sort Configuration ───────────────────────────────────────────────────────

export type SortField =
  | "title"
  | "shop_name"
  | "price"
  | "trend_score"
  | "demand_score"
  | "competition_score"
  | "opportunity_score";

export type SortDirection = "asc" | "desc";

export interface SortConfig {
  field: SortField;
  direction: SortDirection;
}
