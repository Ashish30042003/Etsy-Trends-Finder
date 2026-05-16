"use client";

import { useState, useCallback } from "react";
import SearchBar from "@/components/SearchBar";
import ProductTable from "@/components/ProductTable";
import TrendChart from "@/components/TrendChart";
import ExportButton from "@/components/ExportButton";
import type { SearchRequest, SearchResponse } from "@/types";

const BACKEND_URL = process.env.NEXT_PUBLIC_BACKEND_URL || "http://localhost:8000";

export default function Home() {
  const [searchResponse, setSearchResponse] = useState<SearchResponse | null>(null);
  const [isLoading, setIsLoading] = useState(false);
  const [searchError, setSearchError] = useState<string | null>(null);

  const handleSearch = useCallback(async (request: SearchRequest) => {
    setIsLoading(true);
    setSearchError(null);

    try {
      const response = await fetch(`${BACKEND_URL}/api/search`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(request),
      });

      const data = await response.json();

      if (!response.ok) {
        throw new Error(data.detail || data.error || "Search failed");
      }

      setSearchResponse(data as SearchResponse);
    } catch (error) {
      const message =
        error instanceof Error
          ? error.message
          : "Failed to connect to the analysis service";
      setSearchError(message);
      throw error;
    } finally {
      setIsLoading(false);
    }
  }, []);

  return (
    <main className="min-h-screen">
      {/* Hero Section */}
      <header className="relative pt-16 pb-12 px-4">
        <div className="max-w-5xl mx-auto text-center">
          {/* Logo / Brand */}
          <div className="inline-flex items-center gap-2 px-4 py-1.5 rounded-full bg-violet-500/10 border border-violet-500/20 mb-6">
            <span className="w-2 h-2 bg-violet-500 rounded-full animate-pulse" />
            <span className="text-xs font-semibold text-violet-400 uppercase tracking-wider">
              AI-Powered Market Intelligence
            </span>
          </div>

          <h1 className="text-5xl sm:text-6xl font-extrabold bg-gradient-to-r from-white via-slate-200 to-slate-400 bg-clip-text text-transparent leading-tight">
            Etsy Trend Finder
          </h1>
          <p className="mt-4 text-lg text-slate-400 max-w-2xl mx-auto leading-relaxed">
            Discover trending products, analyze market opportunities, and get
            AI-powered insights to dominate your Etsy niche.
          </p>

          {/* Search Bar */}
          <div className="mt-10">
            <SearchBar onSearch={handleSearch} isLoading={isLoading} />
          </div>
        </div>
      </header>

      {/* Results Section */}
      <section className="px-4 pb-20">
        <div className="max-w-7xl mx-auto">
          {/* Loading State */}
          {isLoading && (
            <div className="flex flex-col items-center justify-center py-20 gap-4 animate-in fade-in">
              <div className="relative">
                <div className="w-16 h-16 border-4 border-violet-500/20 rounded-full animate-spin border-t-violet-500" />
                <div className="absolute inset-0 w-16 h-16 border-4 border-transparent rounded-full animate-spin-slow border-b-fuchsia-500/30" />
              </div>
              <div className="text-center">
                <p className="text-lg font-medium text-white">Analyzing market trends...</p>
                <p className="text-sm text-slate-400 mt-1">
                  Fetching listings, scoring opportunities, and generating AI insights
                </p>
              </div>
            </div>
          )}

          {/* Error State */}
          {searchError && !isLoading && (
            <div className="max-w-2xl mx-auto mt-8">
              <div className="flex items-start gap-4 p-6 bg-red-500/5 border border-red-500/20 rounded-2xl">
                <div className="shrink-0 w-10 h-10 flex items-center justify-center bg-red-500/10 rounded-xl">
                  <svg
                    xmlns="http://www.w3.org/2000/svg"
                    className="h-5 w-5 text-red-400"
                    viewBox="0 0 20 20"
                    fill="currentColor"
                  >
                    <path
                      fillRule="evenodd"
                      d="M18 10a8 8 0 11-16 0 8 8 0 0116 0zm-7 4a1 1 0 11-2 0 1 1 0 012 0zm-1-9a1 1 0 00-1 1v4a1 1 0 102 0V6a1 1 0 00-1-1z"
                      clipRule="evenodd"
                    />
                  </svg>
                </div>
                <div>
                  <h3 className="text-sm font-semibold text-red-400">Search Failed</h3>
                  <p className="text-sm text-slate-400 mt-1">{searchError}</p>
                  <p className="text-xs text-slate-500 mt-2">
                    Try a different keyword, or check that the backend service is running.
                  </p>
                </div>
              </div>
            </div>
          )}

          {/* Results */}
          {searchResponse && !isLoading && (
            <div className="space-y-8 animate-in fade-in slide-in-from-bottom-4 duration-500">
              {/* Stats Bar */}
              <div className="flex flex-wrap items-center justify-between gap-4 px-2">
                <div className="flex items-center gap-6">
                  <div>
                    <span className="text-sm text-slate-500">Results for</span>
                    <h2 className="text-2xl font-bold text-white">
                      &quot;{searchResponse.keyword}&quot;
                    </h2>
                  </div>
                  <div className="flex items-center gap-4">
                    <div className="text-center">
                      <div className="text-2xl font-bold text-violet-400">
                        {searchResponse.total_results}
                      </div>
                      <div className="text-xs text-slate-500">Products</div>
                    </div>
                    {searchResponse.trend_data && (
                      <div className="text-center">
                        <div
                          className={`text-2xl font-bold ${
                            searchResponse.trend_data.trend_direction === "rising"
                              ? "text-emerald-400"
                              : searchResponse.trend_data.trend_direction === "declining"
                              ? "text-red-400"
                              : "text-amber-400"
                          }`}
                        >
                          {searchResponse.trend_data.trend_direction === "rising"
                            ? "↑"
                            : searchResponse.trend_data.trend_direction === "declining"
                            ? "↓"
                            : "→"}{" "}
                          {searchResponse.trend_data.trend_direction
                            .charAt(0)
                            .toUpperCase() +
                            searchResponse.trend_data.trend_direction.slice(1)}
                        </div>
                        <div className="text-xs text-slate-500">Trend</div>
                      </div>
                    )}
                    {searchResponse.cached && (
                      <span className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full bg-slate-800/50 border border-white/5 text-xs text-slate-400">
                        <span className="w-1.5 h-1.5 bg-amber-500 rounded-full" />
                        Cached
                      </span>
                    )}
                  </div>
                </div>

                <ExportButton
                  keyword={searchResponse.keyword}
                  disabled={searchResponse.results.length === 0}
                />
              </div>

              {/* Trend Chart */}
              {searchResponse.trend_data &&
                searchResponse.trend_data.interest_over_time.length > 0 && (
                  <TrendChart trendData={searchResponse.trend_data} />
                )}

              {/* Product Table */}
              {searchResponse.results.length > 0 ? (
                <ProductTable results={searchResponse.results} />
              ) : (
                <div className="text-center py-16">
                  <div className="w-16 h-16 mx-auto mb-4 flex items-center justify-center bg-slate-800/50 rounded-2xl">
                    <svg
                      xmlns="http://www.w3.org/2000/svg"
                      className="h-8 w-8 text-slate-600"
                      fill="none"
                      viewBox="0 0 24 24"
                      stroke="currentColor"
                    >
                      <path
                        strokeLinecap="round"
                        strokeLinejoin="round"
                        strokeWidth={1.5}
                        d="M9.172 16.172a4 4 0 015.656 0M9 10h.01M15 10h.01M21 12a9 9 0 11-18 0 9 9 0 0118 0z"
                      />
                    </svg>
                  </div>
                  <h3 className="text-lg font-semibold text-slate-300">
                    No trending products found
                  </h3>
                  <p className="text-sm text-slate-500 mt-1">
                    Try a different keyword or broaden your search
                  </p>
                </div>
              )}
            </div>
          )}

          {/* Empty State / Welcome */}
          {!searchResponse && !isLoading && !searchError && (
            <div className="mt-16 grid grid-cols-1 md:grid-cols-3 gap-6 max-w-4xl mx-auto">
              {[
                {
                  icon: "🔍",
                  title: "Search & Discover",
                  desc: "Enter any keyword, niche, or product skill to find trending Etsy products",
                },
                {
                  icon: "📊",
                  title: "AI-Powered Scoring",
                  desc: "Products are ranked by trend momentum, demand, competition, and profit opportunity",
                },
                {
                  icon: "💡",
                  title: "Market Insights",
                  desc: "Get AI-generated recommendations, winning tags, and pricing strategies",
                },
              ].map((feature, i) => (
                <div
                  key={i}
                  className="group p-6 bg-slate-900/40 backdrop-blur-sm border border-white/5 rounded-2xl hover:bg-slate-900/60 hover:border-violet-500/20 transition-all duration-300"
                >
                  <div className="w-12 h-12 flex items-center justify-center bg-slate-800/50 rounded-xl text-2xl mb-4 group-hover:scale-110 transition-transform">
                    {feature.icon}
                  </div>
                  <h3 className="text-base font-semibold text-white mb-1">
                    {feature.title}
                  </h3>
                  <p className="text-sm text-slate-400 leading-relaxed">
                    {feature.desc}
                  </p>
                </div>
              ))}
            </div>
          )}
        </div>
      </section>

      {/* Footer */}
      <footer className="border-t border-white/5 py-6 px-4">
        <div className="max-w-7xl mx-auto flex items-center justify-between text-xs text-slate-500">
          <span>Etsy Trend Finder — AI Market Intelligence</span>
          <span>Powered by Etsy API, Google Trends & Claude AI</span>
        </div>
      </footer>
    </main>
  );
}
