"use client";

import React, { useState } from "react";
import type { HelplineEntry } from "@/types";

// Helplines are embedded here (read from helplines.json at build time in production)
// In this demo version they are statically imported for zero-latency display
const HELPLINES: HelplineEntry[] = [
  {
    name: "Tele-MANAS (India)",
    region_code: "IN",
    phone: "14416",
    sms_number: null,
    chat_url: null,
    available: "24/7",
    language: ["en", "hi"],
    notes: "Government of India Ministry of Health",
  },
  {
    name: "iCall — TISS",
    region_code: "IN",
    phone: "9152987821",
    sms_number: null,
    chat_url: "https://icallhelpline.org",
    available: "Mon–Sat 8am–10pm IST",
    language: ["en", "hi"],
    notes: null,
  },
  {
    name: "988 Suicide & Crisis Lifeline",
    region_code: "US",
    phone: "988",
    sms_number: "988",
    chat_url: "https://988lifeline.org/chat",
    available: "24/7",
    language: ["en", "es"],
    notes: "Call or text 988",
  },
  {
    name: "Samaritans UK",
    region_code: "GB",
    phone: "116 123",
    sms_number: null,
    chat_url: "https://www.samaritans.org",
    available: "24/7",
    language: ["en"],
    notes: null,
  },
  {
    name: "Befrienders Worldwide",
    region_code: "INTL",
    phone: null,
    sms_number: null,
    chat_url: "https://www.befrienders.org",
    available: "Varies",
    language: ["multi"],
    notes: "Find your local crisis centre",
  },
];

export default function SafetyBar(): React.JSX.Element {
  const [drawerOpen, setDrawerOpen] = useState(false);
  const [regionFilter, setRegionFilter] = useState<string>("ALL");

  const regions = ["ALL", ...Array.from(new Set(HELPLINES.map((h) => h.region_code)))];
  const filtered =
    regionFilter === "ALL" ? HELPLINES : HELPLINES.filter((h) => h.region_code === regionFilter);

  return (
    <>
      {/* ── Persistent safety bar ── */}
      <div
        className="w-full bg-white border-b border-border px-4 py-2 flex items-center justify-between gap-4 text-sm"
        role="banner"
        aria-label="Safety information bar"
      >
        <p className="text-muted text-xs leading-tight max-w-xl">
          <span className="font-medium text-text">⚠️ Important:</span>{" "}
          This service provides emotional support and information only — it is{" "}
          <strong>not</strong> a substitute for professional mental health treatment or emergency
          services.
        </p>
        <button
          onClick={() => setDrawerOpen(true)}
          className="flex-shrink-0 bg-crisis text-white text-xs font-semibold px-3 py-1.5 rounded-md hover:bg-red-700 transition-colors focus-visible:ring-2 focus-visible:ring-crisis"
          aria-haspopup="dialog"
        >
          Get Immediate Help
        </button>
      </div>

      {/* ── Helpline drawer ── */}
      {drawerOpen && (
        <div
          className="fixed inset-0 z-50 flex items-end sm:items-center justify-center bg-black/40"
          role="dialog"
          aria-modal="true"
          aria-label="Crisis helplines"
          onClick={(e) => { if (e.target === e.currentTarget) setDrawerOpen(false); }}
        >
          <div className="bg-white w-full sm:max-w-lg rounded-t-2xl sm:rounded-2xl shadow-xl p-6 max-h-[85vh] overflow-y-auto">
            <div className="flex items-center justify-between mb-4">
              <h2 className="text-lg font-semibold text-text">Crisis Support Lines</h2>
              <button
                onClick={() => setDrawerOpen(false)}
                className="text-muted hover:text-text text-xl leading-none"
                aria-label="Close helpline drawer"
              >
                ×
              </button>
            </div>

            <p className="text-sm text-muted mb-4">
              These services are free, confidential, and available to listen without judgment.
              You do not need to be in crisis to call — reaching out is a sign of courage.
            </p>

            {/* Region filter */}
            <div className="flex gap-2 flex-wrap mb-4">
              {regions.map((r) => (
                <button
                  key={r}
                  onClick={() => setRegionFilter(r)}
                  className={`text-xs px-2.5 py-1 rounded-full border transition-colors ${
                    regionFilter === r
                      ? "bg-accent text-white border-accent"
                      : "border-border text-muted hover:border-accent"
                  }`}
                >
                  {r}
                </button>
              ))}
            </div>

            {/* Helpline cards */}
            <div className="space-y-3">
              {filtered.map((h) => (
                <div key={h.name} className="border border-border rounded-lg p-3 bg-surface">
                  <div className="flex items-start justify-between gap-2">
                    <div>
                      <p className="font-medium text-sm text-text">{h.name}</p>
                      <p className="text-xs text-muted mt-0.5">{h.available}</p>
                      {h.notes && <p className="text-xs text-muted mt-0.5">{h.notes}</p>}
                    </div>
                    <span className="text-xs bg-surface border border-border rounded px-1.5 py-0.5 text-muted flex-shrink-0">
                      {h.region_code}
                    </span>
                  </div>
                  <div className="flex flex-wrap gap-2 mt-2">
                    {h.phone && (
                      <a
                        href={`tel:${h.phone}`}
                        className="text-xs font-semibold text-accent hover:underline"
                        aria-label={`Call ${h.name}: ${h.phone}`}
                      >
                        📞 {h.phone}
                      </a>
                    )}
                    {h.sms_number && (
                      <span className="text-xs text-muted">💬 Text: {h.sms_number}</span>
                    )}
                    {h.chat_url && (
                      <a
                        href={h.chat_url}
                        target="_blank"
                        rel="noopener noreferrer"
                        className="text-xs text-accent hover:underline"
                      >
                        🌐 Online Chat
                      </a>
                    )}
                  </div>
                </div>
              ))}
            </div>

            <p className="text-xs text-muted mt-5 border-t border-border pt-4">
              What to say when you call:{" "}
              <em>
                "I've been having some really difficult thoughts and I needed to talk to someone."
              </em>{" "}
              You don't need the right words — they will guide you gently.
            </p>
          </div>
        </div>
      )}
    </>
  );
}
