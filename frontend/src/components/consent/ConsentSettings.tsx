"use client";

import React, { useEffect, useState } from "react";
import {
  deleteAllData,
  getConsentStatus,
  grantConsent,
  revokeConsent,
} from "@/lib/api";
import type { ConsentScope, ConsentStatusItem } from "@/types";

const SCOPE_META: Record<ConsentScope, { label: string; description: string }> = {
  MOOD_TRACKING: {
    label: "Mood & Journal Tracking",
    description: "Save your daily mood check-ins and journal entries to generate personalised insights.",
  },
  STRESS_ALERTS: {
    label: "Proactive Stress Alerts",
    description: "Receive a notification when your stress forecast reaches a concerning level.",
  },
  TRUSTED_CONTACT_ALERTS: {
    label: "Trusted Contact Alerts",
    description: "Allow a trusted contact to be notified (without your journal content) when alerts trigger.",
  },
  ANONYMOUS_ANALYTICS: {
    label: "Anonymous Usage Analytics",
    description: "Help improve MindBridge by sharing fully anonymised interaction data. No personal information is included.",
  },
};

const ALL_SCOPES = Object.keys(SCOPE_META) as ConsentScope[];
const USER_ID = "demo_user";

export default function ConsentSettings(): React.JSX.Element {
  const [statuses, setStatuses] = useState<Record<ConsentScope, boolean>>({
    MOOD_TRACKING: false,
    STRESS_ALERTS: false,
    TRUSTED_CONTACT_ALERTS: false,
    ANONYMOUS_ANALYTICS: false,
  });
  const [loading, setLoading] = useState(false);
  const [deleted, setDeleted] = useState(false);
  const [fetchError, setFetchError] = useState(false);

  const refreshStatuses = async () => {
    try {
      const items: ConsentStatusItem[] = await getConsentStatus(USER_ID);
      const map: Record<string, boolean> = {};
      items.forEach((item) => { map[item.scope] = item.granted; });
      setStatuses((prev) => ({ ...prev, ...map }));
      setFetchError(false);
    } catch {
      setFetchError(true);
    }
  };

  useEffect(() => { void refreshStatuses(); }, []);

  const handleToggle = async (scope: ConsentScope) => {
    setLoading(true);
    try {
      if (statuses[scope]) {
        await revokeConsent(USER_ID, scope);
      } else {
        await grantConsent(USER_ID, scope);
      }
      await refreshStatuses();
    } catch {
      // show error inline — no alert()
    } finally {
      setLoading(false);
    }
  };

  const handleDeleteAll = async () => {
    if (!window.confirm("This will permanently delete all your data from this device. Are you sure?")) return;
    setLoading(true);
    try {
      await deleteAllData(USER_ID);
      setDeleted(true);
    } finally {
      setLoading(false);
    }
  };

  if (deleted) {
    return (
      <div className="bg-white border border-border rounded-xl p-6 text-center">
        <p className="text-sm text-safe font-medium">✓ All your data has been deleted.</p>
        <p className="text-xs text-muted mt-1">Your session has been cleared.</p>
      </div>
    );
  }

  return (
    <div className="space-y-5">
      <div className="bg-white border border-border rounded-xl p-5 shadow-sm">
        <h2 className="font-semibold text-base text-text mb-1">Privacy & Consent</h2>
        <p className="text-xs text-muted mb-5">
          You are always in control. Toggle any feature on or off at any time.
          No proactive actions are taken without your explicit consent.
        </p>

        {fetchError && (
          <p className="text-xs text-warn mb-4">
            Backend not reachable — toggle states shown are local only.
          </p>
        )}

        <div className="space-y-4">
          {ALL_SCOPES.map((scope) => {
            const meta = SCOPE_META[scope];
            const granted = statuses[scope] ?? false;
            return (
              <div key={scope} className="flex items-start gap-4">
                <button
                  role="switch"
                  aria-checked={granted}
                  aria-label={meta.label}
                  onClick={() => void handleToggle(scope)}
                  disabled={loading}
                  className={`mt-0.5 flex-shrink-0 w-10 h-5.5 rounded-full border transition-colors relative ${
                    granted ? "bg-accent border-accent" : "bg-surface border-border"
                  } disabled:opacity-50`}
                  style={{ width: "2.5rem", height: "1.375rem" }}
                >
                  <span
                    className={`absolute top-0.5 left-0.5 w-4 h-4 rounded-full bg-white shadow transition-transform ${
                      granted ? "translate-x-4" : "translate-x-0"
                    }`}
                  />
                </button>
                <div>
                  <p className={`text-sm font-medium ${granted ? "text-text" : "text-muted"}`}>
                    {meta.label}
                  </p>
                  <p className="text-xs text-muted mt-0.5">{meta.description}</p>
                </div>
              </div>
            );
          })}
        </div>
      </div>

      {/* Data deletion */}
      <div className="bg-white border border-border rounded-xl p-5 shadow-sm">
        <h3 className="font-semibold text-sm text-text mb-1">Your Data Rights</h3>
        <p className="text-xs text-muted mb-4">
          MindBridge stores your mood logs and consent preferences locally.
          You can permanently delete everything at any time.
        </p>
        <button
          onClick={() => void handleDeleteAll()}
          disabled={loading}
          className="text-sm text-crisis border border-crisis rounded-lg px-4 py-2 hover:bg-red-50 transition-colors disabled:opacity-50"
        >
          Delete All My Data
        </button>
        <p className="text-xs text-muted mt-2">
          This action is irreversible. All mood logs, journal entries, and consent records will be permanently removed.
        </p>
      </div>
    </div>
  );
}
