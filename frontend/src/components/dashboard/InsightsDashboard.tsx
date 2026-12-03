"use client";

import React, { useEffect, useState } from "react";
import {
  LineChart,
  Line,
  XAxis,
  YAxis,
  Tooltip,
  ResponsiveContainer,
  ReferenceLine,
} from "recharts";
import { getForecast } from "@/lib/api";
import type { AlertTier, ForecastResponse, MoodEntry, Trend } from "@/types";

const TIER_CONFIG: Record<AlertTier, { color: string; label: string; bg: string }> = {
  NONE:  { color: "#16a34a", label: "No concerns",         bg: "bg-green-50 border-green-200 text-green-800" },
  WATCH: { color: "#2563eb", label: "Worth monitoring",    bg: "bg-blue-50 border-blue-200 text-blue-800" },
  WARN:  { color: "#d97706", label: "Stress rising",       bg: "bg-amber-50 border-amber-200 text-amber-800" },
  ACT:   { color: "#dc2626", label: "Support recommended", bg: "bg-red-50 border-red-200 text-red-800" },
};

const TREND_ICON: Record<Trend, string> = {
  IMPROVING: "↓ Improving",
  STABLE:    "→ Stable",
  WORSENING: "↑ Worsening",
  VOLATILE:  "⟺ Volatile",
};

interface InsightsDashboardProps {
  moodHistory: MoodEntry[];
}

export default function InsightsDashboard({ moodHistory }: InsightsDashboardProps): React.JSX.Element {
  const [forecast, setForecast] = useState<ForecastResponse | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (moodHistory.length < 3) return;
    setLoading(true);
    setError(null);
    getForecast("demo_user", moodHistory, 7)
      .then(setForecast)
      .catch((e: Error) => setError(e.message))
      .finally(() => setLoading(false));
  }, [moodHistory]);

  // Chart data: mood score over time
  const chartData = moodHistory.slice(-14).map((m) => ({
    date: m.date.slice(5),   // MM-DD
    mood: m.score,
    stress: Math.round((5 - m.score) * 22.5),
  }));

  if (moodHistory.length === 0) {
    return (
      <div className="bg-white border border-border rounded-xl p-6 text-center text-sm text-muted">
        Start logging your mood in the Journal tab to see your personalised insights here.
      </div>
    );
  }

  return (
    <div className="space-y-5">
      {/* Mood chart */}
      <div className="bg-white border border-border rounded-xl p-5 shadow-sm">
        <h3 className="font-semibold text-sm text-text mb-4">14-Day Mood Trend</h3>
        <ResponsiveContainer width="100%" height={160}>
          <LineChart data={chartData} margin={{ top: 5, right: 10, left: -20, bottom: 0 }}>
            <XAxis dataKey="date" tick={{ fontSize: 10, fill: "#57606a" }} />
            <YAxis domain={[1, 5]} ticks={[1, 2, 3, 4, 5]} tick={{ fontSize: 10, fill: "#57606a" }} />
            <Tooltip
              contentStyle={{ fontSize: 11, border: "1px solid #e5e7eb" }}
              formatter={(v: number) => [v, "Mood (1–5)"]}
            />
            <ReferenceLine y={3} stroke="#e5e7eb" strokeDasharray="4 2" />
            <Line
              type="monotone"
              dataKey="mood"
              stroke="#3b82d4"
              strokeWidth={2}
              dot={{ r: 3, fill: "#3b82d4" }}
              activeDot={{ r: 5 }}
            />
          </LineChart>
        </ResponsiveContainer>
      </div>

      {/* Forecast card */}
      {loading && (
        <div className="bg-white border border-border rounded-xl p-5 text-sm text-muted animate-pulse">
          Computing your forecast…
        </div>
      )}

      {error && (
        <div className="bg-white border border-red-200 rounded-xl p-5 text-sm text-crisis">
          Forecast unavailable — backend not reachable. Start the backend server to see insights.
        </div>
      )}

      {forecast && !loading && (
        <>
          {/* Score + tier */}
          <div className={`border rounded-xl p-5 ${TIER_CONFIG[forecast.alert_tier].bg}`}>
            <div className="flex items-start justify-between gap-4">
              <div>
                <p className="text-xs font-semibold uppercase tracking-wide opacity-70 mb-1">
                  7-Day Stress-Peak Score
                </p>
                <p className="text-4xl font-bold">{forecast.score.toFixed(0)}<span className="text-lg font-normal">/100</span></p>
                <p className="text-sm mt-1 font-medium">
                  {TIER_CONFIG[forecast.alert_tier].label} · {TREND_ICON[forecast.trend]}
                </p>
              </div>
              <div className="text-right">
                <span
                  className="text-2xl"
                  aria-label={`Alert tier: ${forecast.alert_tier}`}
                >
                  {forecast.alert_tier === "NONE" ? "🟢" :
                   forecast.alert_tier === "WATCH" ? "🔵" :
                   forecast.alert_tier === "WARN" ? "🟡" : "🔴"}
                </span>
              </div>
            </div>
          </div>

          {/* Drivers */}
          {forecast.drivers.length > 0 && (
            <div className="bg-white border border-border rounded-xl p-5 shadow-sm">
              <h3 className="font-semibold text-sm text-text mb-3">Detected Patterns</h3>
              <ul className="space-y-1.5">
                {forecast.drivers.map((d, i) => (
                  <li key={i} className="text-sm text-muted flex gap-2">
                    <span className="text-warn mt-0.5 flex-shrink-0">•</span>
                    {d}
                  </li>
                ))}
              </ul>
            </div>
          )}

          {/* Recommendation */}
          <div className="bg-white border border-border rounded-xl p-5 shadow-sm">
            <h3 className="font-semibold text-sm text-text mb-2">Suggested Micro-Plan</h3>
            <div className="text-sm text-muted whitespace-pre-line leading-relaxed">
              {forecast.recommendation}
            </div>
          </div>
        </>
      )}
    </div>
  );
}
