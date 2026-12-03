"use client";

import React, { useState } from "react";
import JournalForm from "@/components/journal/JournalForm";
import type { MoodEntry } from "@/types";

export default function JournalPage(): React.JSX.Element {
  const [entries, setEntries] = useState<MoodEntry[]>([]);

  const handleSave = (entry: MoodEntry) => {
    setEntries((prev) => {
      // Replace today's entry if already exists
      const withoutToday = prev.filter((e) => e.date !== entry.date);
      return [...withoutToday, entry].sort((a, b) => a.date.localeCompare(b.date));
    });
  };

  return (
    <section aria-label="Guided journaling and mood check-in">
      <h1 className="text-xl font-semibold text-text mb-5">Journal & Mood Check-In</h1>
      <JournalForm onSave={handleSave} />

      {entries.length > 0 && (
        <div className="mt-6 bg-white border border-border rounded-xl p-5 shadow-sm">
          <h2 className="font-semibold text-sm text-text mb-3">Recent Check-Ins</h2>
          <div className="space-y-2">
            {[...entries].reverse().slice(0, 7).map((e) => (
              <div key={e.date} className="flex items-center gap-3 text-sm border-b border-border pb-2 last:border-0">
                <span className="text-muted text-xs w-20 flex-shrink-0">{e.date}</span>
                <span className="font-medium text-text">
                  {["😔","😕","😐","🙂","😊"][e.score - 1]} {e.mood?.replace(/_/g, " ") ?? "—"}
                </span>
                {e.tags.length > 0 && (
                  <span className="text-xs text-muted">
                    {e.tags.slice(0, 3).map((t) => t.replace(/_/g, " ")).join(", ")}
                  </span>
                )}
              </div>
            ))}
          </div>
        </div>
      )}

      <p className="text-xs text-muted mt-5 text-center">
        Your journal entries feed the Insights dashboard — check it after a few days for patterns.
      </p>
    </section>
  );
}
