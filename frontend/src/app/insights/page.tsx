"use client";

import React, { useState } from "react";
import InsightsDashboard from "@/components/dashboard/InsightsDashboard";
import type { MoodEntry } from "@/types";

// Synthetic seed data so the dashboard shows immediately in demo mode
const DEMO_MOOD: MoodEntry[] = [
  { date: "2024-11-01", score: 4, tags: [] },
  { date: "2024-11-02", score: 4, tags: [] },
  { date: "2024-11-03", score: 3, tags: [] },
  { date: "2024-11-04", score: 4, tags: [] },
  { date: "2024-11-05", score: 3, tags: [] },
  { date: "2024-11-06", score: 3, tags: ["poor_sleep"] },
  { date: "2024-11-07", score: 2, tags: ["poor_sleep", "low_energy"] },
  { date: "2024-11-08", score: 2, tags: ["poor_sleep", "low_energy", "late_night_entry"] },
  { date: "2024-11-09", score: 2, tags: ["low_energy", "late_night_entry"] },
  { date: "2024-11-10", score: 2, tags: ["hopelessness", "poor_sleep"] },
  { date: "2024-11-11", score: 1, tags: ["hopelessness", "isolation"] },
  { date: "2024-11-12", score: 1, tags: ["hopelessness", "isolation", "low_energy"] },
  { date: "2024-11-13", score: 1, tags: ["burdensomeness", "hopelessness"] },
  { date: "2024-11-14", score: 1, tags: ["burdensomeness", "hopelessness", "poor_sleep"] },
];

export default function InsightsPage(): React.JSX.Element {
  // In production this comes from persisted mood logs
  const [moodHistory] = useState<MoodEntry[]>(DEMO_MOOD);

  return (
    <section aria-label="Preventive insights dashboard">
      <h1 className="text-xl font-semibold text-text mb-5">Preventive Insights</h1>
      <p className="text-sm text-muted mb-5">
        Your 7-day stress forecast is computed from your mood check-ins and conversation patterns.
        All analysis is local — no personal data is sent externally.
      </p>
      <InsightsDashboard moodHistory={moodHistory} />
    </section>
  );
}
