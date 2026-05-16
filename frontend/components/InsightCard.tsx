"use client";

import type { AIInsight } from "@/types";

interface InsightCardProps {
  insight: AIInsight;
}

export default function InsightCard({ insight }: InsightCardProps) {
  const saturationColors = {
    low: {
      bg: "bg-emerald-500/10",
      border: "border-emerald-500/30",
      text: "text-emerald-400",
      dot: "bg-emerald-500",
    },
    medium: {
      bg: "bg-amber-500/10",
      border: "border-amber-500/30",
      text: "text-amber-400",
      dot: "bg-amber-500",
    },
    high: {
      bg: "bg-red-500/10",
      border: "border-red-500/30",
      text: "text-red-400",
      dot: "bg-red-500",
    },
  };

  const sat = saturationColors[insight.saturation_level] || saturationColors.medium;

  return (
    <div className="bg-slate-800/50 backdrop-blur-sm rounded-xl border border-white/5 p-5 space-y-4 animate-in fade-in slide-in-from-bottom-2 duration-300">
      {/* Header Row */}
      <div className="flex items-center justify-between">
        <h4 className="text-sm font-semibold text-slate-300 uppercase tracking-wider">
          AI Market Insight
        </h4>
        <div
          className={`flex items-center gap-1.5 px-2.5 py-1 rounded-full text-xs font-medium ${sat.bg} ${sat.border} border ${sat.text}`}
        >
          <span className={`w-1.5 h-1.5 rounded-full ${sat.dot}`} />
          {insight.saturation_level.charAt(0).toUpperCase() +
            insight.saturation_level.slice(1)}{" "}
          Saturation
        </div>
      </div>

      {/* Summary */}
      <p className="text-slate-300 text-sm leading-relaxed">{insight.summary}</p>

      {/* Winning Tags */}
      {insight.winning_tags.length > 0 && (
        <div>
          <span className="text-xs font-medium text-slate-500 uppercase tracking-wider">
            Winning Tags
          </span>
          <div className="mt-1.5 flex flex-wrap gap-2">
            {insight.winning_tags.map((tag, i) => (
              <span
                key={i}
                className="inline-flex items-center px-2.5 py-1 rounded-lg bg-violet-500/10 border border-violet-500/20 text-violet-300 text-xs font-medium"
              >
                #{tag}
              </span>
            ))}
          </div>
        </div>
      )}

      {/* Price Range & Recommendation */}
      <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
        {insight.suggested_price_range && (
          <div className="bg-slate-900/50 rounded-lg p-3">
            <span className="text-xs font-medium text-slate-500 uppercase tracking-wider">
              Suggested Price Range
            </span>
            <p className="mt-1 text-lg font-semibold text-emerald-400">
              {insight.suggested_price_range}
            </p>
          </div>
        )}

        {insight.recommendation && (
          <div className="bg-slate-900/50 rounded-lg p-3">
            <span className="text-xs font-medium text-slate-500 uppercase tracking-wider">
              Recommendation
            </span>
            <p className="mt-1 text-sm text-slate-300">{insight.recommendation}</p>
          </div>
        )}
      </div>

      {/* Error indicator */}
      {insight.error && (
        <div className="flex items-center gap-2 text-xs text-amber-400/70">
          <svg
            xmlns="http://www.w3.org/2000/svg"
            className="h-3.5 w-3.5"
            viewBox="0 0 20 20"
            fill="currentColor"
          >
            <path
              fillRule="evenodd"
              d="M8.257 3.099c.765-1.36 2.722-1.36 3.486 0l5.58 9.92c.75 1.334-.213 2.98-1.742 2.98H4.42c-1.53 0-2.493-1.646-1.743-2.98l5.58-9.92zM11 13a1 1 0 11-2 0 1 1 0 012 0zm-1-8a1 1 0 00-1 1v3a1 1 0 002 0V6a1 1 0 00-1-1z"
              clipRule="evenodd"
            />
          </svg>
          <span>AI analysis unavailable — showing estimated insights</span>
        </div>
      )}
    </div>
  );
}
