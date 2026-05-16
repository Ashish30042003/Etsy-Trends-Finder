"use client";

import { useState, useMemo } from "react";
import type { ProductResult, SortConfig, SortField, SortDirection } from "@/types";
import InsightCard from "./InsightCard";

interface ProductTableProps {
  results: ProductResult[];
}

function getScoreColor(score: number): string {
  if (score >= 70) return "text-emerald-400";
  if (score >= 40) return "text-amber-400";
  return "text-red-400";
}

function getScoreBg(score: number): string {
  if (score >= 70) return "bg-emerald-500/10 border-emerald-500/20";
  if (score >= 40) return "bg-amber-500/10 border-amber-500/20";
  return "bg-red-500/10 border-red-500/20";
}

export default function ProductTable({ results }: ProductTableProps) {
  const [sortConfig, setSortConfig] = useState<SortConfig>({
    field: "opportunity_score",
    direction: "desc",
  });
  const [expandedRow, setExpandedRow] = useState<string | null>(null);
  const [currentPage, setCurrentPage] = useState(1);
  const pageSize = 10;

  const sortedResults = useMemo(() => {
    const sorted = [...results].sort((a, b) => {
      let aVal: string | number;
      let bVal: string | number;

      switch (sortConfig.field) {
        case "title":
          aVal = a.listing.title.toLowerCase();
          bVal = b.listing.title.toLowerCase();
          break;
        case "shop_name":
          aVal = a.listing.shop_name.toLowerCase();
          bVal = b.listing.shop_name.toLowerCase();
          break;
        case "price":
          aVal = a.listing.price;
          bVal = b.listing.price;
          break;
        case "trend_score":
          aVal = a.score.trend_score;
          bVal = b.score.trend_score;
          break;
        case "demand_score":
          aVal = a.score.demand_score;
          bVal = b.score.demand_score;
          break;
        case "competition_score":
          aVal = a.score.competition_score;
          bVal = b.score.competition_score;
          break;
        case "opportunity_score":
          aVal = a.score.opportunity_score;
          bVal = b.score.opportunity_score;
          break;
        default:
          return 0;
      }

      if (aVal < bVal) return sortConfig.direction === "asc" ? -1 : 1;
      if (aVal > bVal) return sortConfig.direction === "asc" ? 1 : -1;
      return 0;
    });
    return sorted;
  }, [results, sortConfig]);

  const totalPages = Math.ceil(sortedResults.length / pageSize);
  const pagedResults = sortedResults.slice(
    (currentPage - 1) * pageSize,
    currentPage * pageSize
  );

  const handleSort = (field: SortField) => {
    setSortConfig((prev) => ({
      field,
      direction: prev.field === field && prev.direction === "desc" ? "asc" : "desc",
    }));
    setCurrentPage(1);
  };

  const SortIcon = ({ field }: { field: SortField }) => {
    if (sortConfig.field !== field) {
      return (
        <svg className="w-3.5 h-3.5 opacity-30" fill="currentColor" viewBox="0 0 20 20">
          <path d="M5 8l5-5 5 5H5zm10 4l-5 5-5-5h10z" />
        </svg>
      );
    }
    return sortConfig.direction === "desc" ? (
      <svg className="w-3.5 h-3.5 text-violet-400" fill="currentColor" viewBox="0 0 20 20">
        <path d="M5 8l5 5 5-5H5z" />
      </svg>
    ) : (
      <svg className="w-3.5 h-3.5 text-violet-400" fill="currentColor" viewBox="0 0 20 20">
        <path d="M15 12l-5-5-5 5h10z" />
      </svg>
    );
  };

  const columns: { field: SortField; label: string; width: string }[] = [
    { field: "title", label: "Title", width: "w-[30%]" },
    { field: "shop_name", label: "Shop", width: "w-[12%]" },
    { field: "price", label: "Price", width: "w-[8%]" },
    { field: "trend_score", label: "Trend", width: "w-[10%]" },
    { field: "demand_score", label: "Demand", width: "w-[10%]" },
    { field: "competition_score", label: "Competition", width: "w-[12%]" },
    { field: "opportunity_score", label: "Opportunity", width: "w-[12%]" },
  ];

  return (
    <div className="w-full">
      <div className="bg-slate-900/60 backdrop-blur-xl border border-white/5 rounded-2xl overflow-hidden shadow-2xl">
        {/* Header */}
        <div className="px-6 py-4 border-b border-white/5 flex items-center justify-between">
          <div>
            <h3 className="text-lg font-semibold text-white">Product Rankings</h3>
            <p className="text-sm text-slate-400 mt-0.5">
              {results.length} products analyzed · Click a row to see AI insights
            </p>
          </div>
          <div className="text-xs text-slate-500">
            Page {currentPage} of {totalPages || 1}
          </div>
        </div>

        {/* Table */}
        <div className="overflow-x-auto">
          <table className="w-full" id="product-table">
            <thead>
              <tr className="border-b border-white/5">
                {columns.map((col) => (
                  <th
                    key={col.field}
                    className={`${col.width} px-4 py-3 text-left text-xs font-semibold text-slate-400 uppercase tracking-wider cursor-pointer hover:text-white transition-colors select-none`}
                    onClick={() => handleSort(col.field)}
                  >
                    <div className="flex items-center gap-1.5">
                      {col.label}
                      <SortIcon field={col.field} />
                    </div>
                  </th>
                ))}
              </tr>
            </thead>
            <tbody>
              {pagedResults.map((result, idx) => (
                <>
                  <tr
                    key={result.listing.listing_id}
                    onClick={() =>
                      setExpandedRow(
                        expandedRow === result.listing.listing_id
                          ? null
                          : result.listing.listing_id
                      )
                    }
                    className={`border-b border-white/5 cursor-pointer transition-all duration-200 ${
                      expandedRow === result.listing.listing_id
                        ? "bg-violet-500/5"
                        : "hover:bg-white/[0.02]"
                    }`}
                  >
                    {/* Title */}
                    <td className="px-4 py-3.5">
                      <div className="flex items-center gap-2">
                        <span className="text-sm text-white font-medium line-clamp-2 leading-snug">
                          {result.listing.title}
                        </span>
                        {result.listing.badge && (
                          <span className="shrink-0 inline-flex px-1.5 py-0.5 rounded text-[10px] font-bold bg-amber-500/15 text-amber-400 border border-amber-500/20">
                            {result.listing.badge}
                          </span>
                        )}
                      </div>
                    </td>

                    {/* Shop */}
                    <td className="px-4 py-3.5 text-sm text-slate-400 truncate max-w-[120px]">
                      {result.listing.shop_name || "—"}
                    </td>

                    {/* Price */}
                    <td className="px-4 py-3.5 text-sm font-medium text-white">
                      ${result.listing.price.toFixed(2)}
                    </td>

                    {/* Trend Score */}
                    <td className="px-4 py-3.5">
                      <span
                        className={`inline-flex items-center justify-center px-2.5 py-1 rounded-lg text-xs font-bold border ${getScoreBg(
                          result.score.trend_score
                        )} ${getScoreColor(result.score.trend_score)}`}
                      >
                        {result.score.trend_score.toFixed(0)}
                      </span>
                    </td>

                    {/* Demand Score */}
                    <td className="px-4 py-3.5">
                      <span
                        className={`inline-flex items-center justify-center px-2.5 py-1 rounded-lg text-xs font-bold border ${getScoreBg(
                          result.score.demand_score
                        )} ${getScoreColor(result.score.demand_score)}`}
                      >
                        {result.score.demand_score.toFixed(0)}
                      </span>
                    </td>

                    {/* Competition Score */}
                    <td className="px-4 py-3.5">
                      <span
                        className={`inline-flex items-center justify-center px-2.5 py-1 rounded-lg text-xs font-bold border ${getScoreBg(
                          result.score.competition_score
                        )} ${getScoreColor(result.score.competition_score)}`}
                      >
                        {result.score.competition_score.toFixed(0)}
                      </span>
                    </td>

                    {/* Opportunity Score */}
                    <td className="px-4 py-3.5">
                      <div className="flex items-center gap-2">
                        <div className="w-16 h-1.5 bg-slate-800 rounded-full overflow-hidden">
                          <div
                            className={`h-full rounded-full transition-all duration-500 ${
                              result.score.opportunity_score >= 70
                                ? "bg-emerald-500"
                                : result.score.opportunity_score >= 40
                                ? "bg-amber-500"
                                : "bg-red-500"
                            }`}
                            style={{
                              width: `${result.score.opportunity_score}%`,
                            }}
                          />
                        </div>
                        <span
                          className={`text-sm font-bold ${getScoreColor(
                            result.score.opportunity_score
                          )}`}
                        >
                          {result.score.opportunity_score.toFixed(0)}
                        </span>
                      </div>
                    </td>
                  </tr>

                  {/* Expanded Insight Row */}
                  {expandedRow === result.listing.listing_id && result.insight && (
                    <tr key={`insight-${result.listing.listing_id}`}>
                      <td colSpan={7} className="px-4 py-4 bg-slate-950/50">
                        <InsightCard insight={result.insight} />
                      </td>
                    </tr>
                  )}
                </>
              ))}
            </tbody>
          </table>
        </div>

        {/* Pagination */}
        {totalPages > 1 && (
          <div className="px-6 py-4 border-t border-white/5 flex items-center justify-between">
            <button
              id="prev-page"
              onClick={() => setCurrentPage((p) => Math.max(1, p - 1))}
              disabled={currentPage === 1}
              className="px-4 py-2 text-sm font-medium text-slate-400 hover:text-white bg-slate-800/50 hover:bg-slate-800 border border-white/5 rounded-lg transition-all disabled:opacity-30 disabled:cursor-not-allowed"
            >
              ← Previous
            </button>

            <div className="flex items-center gap-1">
              {Array.from({ length: totalPages }, (_, i) => i + 1).map((page) => (
                <button
                  key={page}
                  onClick={() => setCurrentPage(page)}
                  className={`w-8 h-8 text-sm font-medium rounded-lg transition-all ${
                    page === currentPage
                      ? "bg-violet-600 text-white"
                      : "text-slate-400 hover:text-white hover:bg-slate-800"
                  }`}
                >
                  {page}
                </button>
              ))}
            </div>

            <button
              id="next-page"
              onClick={() => setCurrentPage((p) => Math.min(totalPages, p + 1))}
              disabled={currentPage === totalPages}
              className="px-4 py-2 text-sm font-medium text-slate-400 hover:text-white bg-slate-800/50 hover:bg-slate-800 border border-white/5 rounded-lg transition-all disabled:opacity-30 disabled:cursor-not-allowed"
            >
              Next →
            </button>
          </div>
        )}
      </div>
    </div>
  );
}
