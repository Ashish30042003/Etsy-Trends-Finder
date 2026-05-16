"use client";

import {
  AreaChart,
  Area,
  XAxis,
  YAxis,
  CartesianGrid,
  Tooltip,
  ResponsiveContainer,
} from "recharts";
import type { TrendData } from "@/types";

interface TrendChartProps {
  trendData: TrendData;
}

export default function TrendChart({ trendData }: TrendChartProps) {
  const directionColors = {
    rising: { stroke: "#10b981", fill: "#10b981", label: "Rising", emoji: "📈" },
    stable: { stroke: "#f59e0b", fill: "#f59e0b", label: "Stable", emoji: "📊" },
    declining: { stroke: "#ef4444", fill: "#ef4444", label: "Declining", emoji: "📉" },
  };

  const style = directionColors[trendData.trend_direction] || directionColors.stable;

  // Build chart data from interest_over_time
  const chartData = trendData.interest_over_time.map((value, index) => {
    const weeksAgo = trendData.interest_over_time.length - 1 - index;
    const date = new Date();
    date.setDate(date.getDate() - weeksAgo * 7);
    return {
      date: date.toLocaleDateString("en-US", { month: "short", day: "numeric" }),
      interest: value,
    };
  });

  if (chartData.length === 0) {
    return (
      <div className="bg-slate-900/60 backdrop-blur-xl border border-white/5 rounded-2xl p-6">
        <h3 className="text-lg font-semibold text-white mb-2">Google Trends</h3>
        <p className="text-sm text-slate-400">
          No trend data available for this keyword.
        </p>
      </div>
    );
  }

  return (
    <div className="bg-slate-900/60 backdrop-blur-xl border border-white/5 rounded-2xl p-6 shadow-2xl">
      {/* Header */}
      <div className="flex items-center justify-between mb-6">
        <div>
          <h3 className="text-lg font-semibold text-white">
            Google Trends — &quot;{trendData.keyword}&quot;
          </h3>
          <p className="text-sm text-slate-400 mt-0.5">
            Interest over the past 3 months
          </p>
        </div>
        <div
          className={`flex items-center gap-2 px-3 py-1.5 rounded-full text-sm font-semibold`}
          style={{
            backgroundColor: `${style.fill}15`,
            color: style.stroke,
            border: `1px solid ${style.fill}30`,
          }}
        >
          <span>{style.emoji}</span>
          <span>{style.label}</span>
        </div>
      </div>

      {/* Chart */}
      <div className="h-64">
        <ResponsiveContainer width="100%" height="100%">
          <AreaChart
            data={chartData}
            margin={{ top: 5, right: 10, left: -10, bottom: 0 }}
          >
            <defs>
              <linearGradient id="trendGradient" x1="0" y1="0" x2="0" y2="1">
                <stop offset="0%" stopColor={style.fill} stopOpacity={0.3} />
                <stop offset="100%" stopColor={style.fill} stopOpacity={0.02} />
              </linearGradient>
            </defs>
            <CartesianGrid
              strokeDasharray="3 3"
              stroke="rgba(255,255,255,0.04)"
              vertical={false}
            />
            <XAxis
              dataKey="date"
              stroke="rgba(255,255,255,0.2)"
              tick={{ fill: "rgba(255,255,255,0.4)", fontSize: 11 }}
              tickLine={false}
              axisLine={false}
              interval="preserveStartEnd"
            />
            <YAxis
              domain={[0, 100]}
              stroke="rgba(255,255,255,0.2)"
              tick={{ fill: "rgba(255,255,255,0.4)", fontSize: 11 }}
              tickLine={false}
              axisLine={false}
            />
            <Tooltip
              contentStyle={{
                backgroundColor: "rgba(15, 23, 42, 0.95)",
                border: "1px solid rgba(255,255,255,0.1)",
                borderRadius: "12px",
                boxShadow: "0 4px 6px -1px rgba(0,0,0,0.3)",
                padding: "12px 16px",
              }}
              labelStyle={{ color: "rgba(255,255,255,0.6)", fontSize: 12, marginBottom: 4 }}
              itemStyle={{ color: style.stroke, fontWeight: 600, fontSize: 14 }}
              formatter={(value) => [`${value ?? 0}`, "Interest"]}
            />
            <Area
              type="monotone"
              dataKey="interest"
              stroke={style.stroke}
              strokeWidth={2.5}
              fill="url(#trendGradient)"
              dot={false}
              activeDot={{
                r: 5,
                stroke: style.stroke,
                strokeWidth: 2,
                fill: "#0f172a",
              }}
            />
          </AreaChart>
        </ResponsiveContainer>
      </div>

      {/* Related Queries */}
      {trendData.related_queries.length > 0 && (
        <div className="mt-5 pt-5 border-t border-white/5">
          <h4 className="text-xs font-semibold text-slate-500 uppercase tracking-wider mb-2">
            Related Rising Queries
          </h4>
          <div className="flex flex-wrap gap-2">
            {trendData.related_queries.map((query, i) => (
              <span
                key={i}
                className="inline-flex items-center px-2.5 py-1 rounded-lg bg-slate-800/50 border border-white/5 text-slate-300 text-xs"
              >
                {query}
              </span>
            ))}
          </div>
        </div>
      )}
    </div>
  );
}
