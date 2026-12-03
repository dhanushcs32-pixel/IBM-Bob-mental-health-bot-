"use client";

import React, { useState } from "react";
import type { JournalMood, MoodEntry } from "@/types";

const MOOD_OPTIONS: { value: number; label: string; emoji: string; mood: JournalMood }[] = [
  { value: 1, label: "Very Low", emoji: "😔", mood: "VERY_LOW" },
  { value: 2, label: "Low", emoji: "😕", mood: "LOW" },
  { value: 3, label: "Neutral", emoji: "😐", mood: "NEUTRAL" },
  { value: 4, label: "Good", emoji: "🙂", mood: "GOOD" },
  { value: 5, label: "Very Good", emoji: "😊", mood: "VERY_GOOD" },
];

const TAG_OPTIONS = [
  "poor_sleep", "low_energy", "hopelessness", "isolation",
  "overwhelmed", "anxious", "grateful", "social", "exercise", "late_night_entry",
];

interface JournalFormProps {
  onSave: (entry: MoodEntry) => void;
}

export default function JournalForm({ onSave }: JournalFormProps): React.JSX.Element {
  const [score, setScore] = useState<number>(3);
  const [note, setNote] = useState("");
  const [tags, setTags] = useState<string[]>([]);
  const [saved, setSaved] = useState(false);

  const toggleTag = (tag: string) => {
    setTags((prev) =>
      prev.includes(tag) ? prev.filter((t) => t !== tag) : [...prev, tag]
    );
  };

  const handleSave = () => {
    const today = new Date().toISOString().split("T")[0] as string;
    const hour = new Date().getHours();
    const entryTags = [...tags];
    if (hour >= 1 && hour <= 5) entryTags.push("late_night_entry");

    const entry: MoodEntry = {
      date: today,
      score,
      tags: entryTags,
      mood: MOOD_OPTIONS.find((m) => m.value === score)?.mood,
      note: note.trim() || undefined,
    };
    onSave(entry);
    setSaved(true);
    setNote("");
    setTags([]);
    setTimeout(() => setSaved(false), 3000);
  };

  return (
    <div className="bg-white border border-border rounded-xl p-5 shadow-sm">
      <h2 className="font-semibold text-base text-text mb-4">Today&apos;s Check-In</h2>

      {/* Mood selector */}
      <fieldset>
        <legend className="text-sm text-muted mb-2">How are you feeling right now?</legend>
        <div className="flex gap-2 flex-wrap">
          {MOOD_OPTIONS.map((m) => (
            <button
              key={m.value}
              onClick={() => setScore(m.value)}
              className={`flex flex-col items-center gap-1 px-3 py-2 rounded-lg border text-xs transition-all ${
                score === m.value
                  ? "border-accent bg-accent/10 text-accent font-medium"
                  : "border-border text-muted hover:border-accent"
              }`}
              aria-pressed={score === m.value}
            >
              <span className="text-xl" aria-hidden="true">{m.emoji}</span>
              {m.label}
            </button>
          ))}
        </div>
      </fieldset>

      {/* Tag selector */}
      <div className="mt-4">
        <p className="text-sm text-muted mb-2">Any of these apply today? (optional)</p>
        <div className="flex flex-wrap gap-1.5">
          {TAG_OPTIONS.map((tag) => (
            <button
              key={tag}
              onClick={() => toggleTag(tag)}
              className={`text-xs px-2.5 py-1 rounded-full border transition-colors ${
                tags.includes(tag)
                  ? "bg-accent text-white border-accent"
                  : "border-border text-muted hover:border-accent"
              }`}
              aria-pressed={tags.includes(tag)}
            >
              {tag.replace(/_/g, " ")}
            </button>
          ))}
        </div>
      </div>

      {/* Journal note */}
      <div className="mt-4">
        <label htmlFor="journal-note" className="text-sm text-muted block mb-1.5">
          Journal (optional — share what&apos;s on your mind)
        </label>
        <textarea
          id="journal-note"
          value={note}
          onChange={(e) => setNote(e.target.value)}
          rows={4}
          placeholder="Write freely — this is a private space for your thoughts…"
          className="w-full border border-border rounded-lg px-3 py-2.5 text-sm text-text bg-white resize-none focus:outline-none focus:border-accent focus:ring-1 focus:ring-accent/30 placeholder:text-muted"
        />
      </div>

      <button
        onClick={handleSave}
        className="mt-4 bg-accent text-white rounded-lg px-5 py-2 text-sm font-medium hover:bg-blue-600 transition-colors"
      >
        {saved ? "✓ Saved" : "Save Check-In"}
      </button>

      {saved && (
        <p className="text-xs text-safe mt-2" role="status">
          Your check-in has been saved. It will be used to personalise your insights.
        </p>
      )}

      <p className="text-xs text-muted mt-3">
        Your journal entries are private and stored only on this device in demo mode.
        PII (names, phone numbers) is automatically redacted before any processing.
      </p>
    </div>
  );
}
