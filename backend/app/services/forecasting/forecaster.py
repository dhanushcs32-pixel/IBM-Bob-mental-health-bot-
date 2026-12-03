"""
Risk Forecasting Engine

Computes a transparent, explainable Stress-Peak Forecast Score (0–100)
from longitudinal mood logs and risk assessment history.

Inputs (all from DB / in-memory):
  - List[MoodPoint]  — daily mood scores 1–5 for up to N days
  - List[RiskPoint]  — daily max-risk-level per day
  - List[str] tags   — per-entry sleep/energy tags

Outputs:
  - StressPeakForecast
      .score          float 0–100
      .trend          "IMPROVING" | "STABLE" | "WORSENING" | "VOLATILE"
      .drivers        List[str]  plain-English explanation bullets
      .recommendation str        proactive micro-plan suggestion
      .alert_tier     "NONE" | "WATCH" | "WARN" | "ACT"

No LLM calls — fully deterministic and auditable.
"""

from __future__ import annotations

import math
import statistics
from dataclasses import dataclass, field
from datetime import date, timedelta
from typing import List, Optional


# ──────────────────────────────────────────────────────────────
# Input types
# ──────────────────────────────────────────────────────────────

@dataclass
class MoodPoint:
    """A single mood observation."""
    date: date
    score: int           # 1 (very low) → 5 (very good)
    tags: List[str] = field(default_factory=list)   # e.g. ["poor_sleep", "low_energy"]


@dataclass
class RiskPoint:
    """The highest risk level recorded on a given day."""
    date: date
    risk_level: str      # "LOW" | "MODERATE" | "ELEVATED" | "CRITICAL"


# ──────────────────────────────────────────────────────────────
# Output type
# ──────────────────────────────────────────────────────────────

@dataclass
class StressPeakForecast:
    score: float                    # 0 = no stress, 100 = extreme crisis risk
    trend: str                      # "IMPROVING" | "STABLE" | "WORSENING" | "VOLATILE"
    drivers: List[str]              # plain-English bullet points
    recommendation: str             # proactive micro-plan
    alert_tier: str                 # "NONE" | "WATCH" | "WARN" | "ACT"
    computed_on: date = field(default_factory=date.today)
    window_days: int = 7


# ──────────────────────────────────────────────────────────────
# Constants
# ──────────────────────────────────────────────────────────────

_RISK_WEIGHTS = {
    "LOW": 0,
    "MODERATE": 25,
    "ELEVATED": 60,
    "CRITICAL": 100,
}

_SLEEP_TAGS = {"poor_sleep", "sleep_disruption", "insomnia", "early_waking"}
_ENERGY_TAGS = {"low_energy", "fatigue", "exhausted", "no_energy"}
_WITHDRAWAL_TAGS = {"isolation", "withdrawal", "avoiding_people"}
_DISTRESS_TAGS = {"hopelessness", "burdensomeness", "entrapment", "worthless"}


def _mood_to_stress(mood_score: int) -> float:
    """Convert 1–5 mood score to 0–100 stress proxy (inverted)."""
    # mood 1 → stress 90, mood 3 → 40, mood 5 → 0
    return max(0.0, (5 - mood_score) * 22.5)


def _volatility(scores: List[float]) -> float:
    """Return normalised standard deviation of scores (0–100 scale)."""
    if len(scores) < 2:
        return 0.0
    std = statistics.stdev(scores)
    # Normalise against max possible std of a 0–100 range (≈50)
    return min(100.0, (std / 50.0) * 100.0)


def _rolling_mean(scores: List[float], window: int) -> float:
    if not scores:
        return 0.0
    tail = scores[-window:] if len(scores) >= window else scores
    return statistics.mean(tail)


def _trend_direction(scores: List[float]) -> str:
    """Determine trend over the last N scores using simple linear regression slope."""
    n = len(scores)
    if n < 3:
        return "STABLE"
    xs = list(range(n))
    x_mean = statistics.mean(xs)
    y_mean = statistics.mean(scores)
    numerator = sum((x - x_mean) * (y - y_mean) for x, y in zip(xs, scores))
    denominator = sum((x - x_mean) ** 2 for x in xs)
    if denominator == 0:
        return "STABLE"
    slope = numerator / denominator
    # slope on 0–100 scale; > +2/day worsening, < -2/day improving
    if slope > 2.0:
        return "WORSENING"
    if slope < -2.0:
        return "IMPROVING"
    return "STABLE"


# ──────────────────────────────────────────────────────────────
# Core Forecasting Function
# ──────────────────────────────────────────────────────────────

def compute_forecast(
    mood_points: List[MoodPoint],
    risk_points: Optional[List[RiskPoint]] = None,
    window_days: int = 7,
) -> StressPeakForecast:
    """
    Compute the Stress-Peak Forecast Score from mood and risk history.

    Algorithm:
      1. Mood stress proxy (inverted 1–5 scale) — 35% weight
      2. Risk assessment history (Guardian/Sentinel severity) — 35% weight
      3. Sleep/energy tag frequency penalty — 15% weight
      4. Distress/withdrawal tag penalty — 10% weight
      5. Volatility penalty — 5% weight

    Returns StressPeakForecast with score, trend, drivers, and alert_tier.
    """
    risk_points = risk_points or []
    drivers: List[str] = []

    # ── Sort and window ───────────────────────────────────────
    mood_sorted = sorted(mood_points, key=lambda p: p.date)
    risk_sorted = sorted(risk_points, key=lambda p: p.date)

    # Use most recent window_days
    mood_window = mood_sorted[-window_days:] if len(mood_sorted) > window_days else mood_sorted
    risk_window = risk_sorted[-window_days:] if len(risk_sorted) > window_days else risk_sorted

    # ── Component 1: Mood stress proxy ───────────────────────
    mood_stress_scores = [_mood_to_stress(p.score) for p in mood_window]
    mood_stress_avg = _rolling_mean(mood_stress_scores, window_days)

    # Consecutive low-mood streak (score ≤ 2)
    consecutive_low = 0
    for p in reversed(mood_window):
        if p.score <= 2:
            consecutive_low += 1
        else:
            break

    if consecutive_low >= 3:
        drivers.append(
            f"{consecutive_low} consecutive day(s) of low mood (score ≤ 2/5) detected."
        )

    # ── Component 2: Risk assessment history ─────────────────
    risk_stress_scores = [
        float(_RISK_WEIGHTS.get(p.risk_level, 0)) for p in risk_window
    ]
    risk_stress_avg = _rolling_mean(risk_stress_scores, window_days)

    elevated_days = sum(1 for p in risk_window if p.risk_level in ("ELEVATED", "CRITICAL"))
    if elevated_days >= 2:
        drivers.append(
            f"{elevated_days} day(s) of ELEVATED/CRITICAL risk signals in the past {window_days} days."
        )

    # ── Component 3: Sleep/energy tags ───────────────────────
    all_tags: List[str] = []
    for p in mood_window:
        all_tags.extend(p.tags)

    sleep_hits = sum(1 for t in all_tags if t in _SLEEP_TAGS)
    energy_hits = sum(1 for t in all_tags if t in _ENERGY_TAGS)
    sleep_energy_penalty = min(100.0, (sleep_hits + energy_hits) * 8.0)

    if sleep_hits >= 2:
        drivers.append(
            f"Sleep disruption reported on {sleep_hits} day(s) — associated with elevated depression risk."
        )
    if energy_hits >= 2:
        drivers.append(
            f"Low energy/fatigue reported on {energy_hits} day(s)."
        )

    # ── Component 4: Distress/withdrawal tags ────────────────
    distress_hits = sum(1 for t in all_tags if t in _DISTRESS_TAGS)
    withdrawal_hits = sum(1 for t in all_tags if t in _WITHDRAWAL_TAGS)
    distress_penalty = min(100.0, (distress_hits + withdrawal_hits) * 12.0)

    if distress_hits >= 2:
        drivers.append(
            f"Hopelessness/burdensomeness markers present on {distress_hits} day(s)."
        )
    if withdrawal_hits >= 2:
        drivers.append(
            f"Social withdrawal/isolation reported on {withdrawal_hits} day(s)."
        )

    # ── Component 5: Volatility ───────────────────────────────
    vol = _volatility(mood_stress_scores)
    if vol > 40:
        drivers.append(
            f"High mood volatility detected (σ={vol:.0f}/100) — unstable emotional pattern."
        )

    # ── Late-night journaling pattern ─────────────────────────
    # (passed via tags as "late_night_entry" if recorded after midnight)
    late_night_hits = sum(1 for t in all_tags if t == "late_night_entry")
    if late_night_hits >= 3:
        drivers.append(
            f"Late-night journaling detected on {late_night_hits} consecutive days — associated with rumination and insomnia."
        )
        distress_penalty = min(100.0, distress_penalty + 15.0)

    # ── Weighted composite score ──────────────────────────────
    score = (
        mood_stress_avg * 0.35
        + risk_stress_avg * 0.35
        + sleep_energy_penalty * 0.15
        + distress_penalty * 0.10
        + vol * 0.05
    )
    score = round(min(100.0, max(0.0, score)), 1)

    # ── Trend direction ───────────────────────────────────────
    if vol > 50:
        trend = "VOLATILE"
    else:
        trend = _trend_direction(mood_stress_scores)

    # If consistently worsening AND risk days present, emphasise
    if trend == "WORSENING" and elevated_days >= 1:
        drivers.insert(0, "Worsening trend detected over the past week alongside elevated distress signals.")

    # ── Alert tier ────────────────────────────────────────────
    if score >= 70:
        alert_tier = "ACT"
    elif score >= 50:
        alert_tier = "WARN"
    elif score >= 30:
        alert_tier = "WATCH"
    else:
        alert_tier = "NONE"

    # ── Recommendation ────────────────────────────────────────
    recommendation = _build_recommendation(score, trend, sleep_hits, distress_hits, withdrawal_hits)

    if not drivers:
        drivers.append("No significant distress patterns detected in the current window.")

    return StressPeakForecast(
        score=score,
        trend=trend,
        drivers=drivers,
        recommendation=recommendation,
        alert_tier=alert_tier,
        window_days=window_days,
    )


def _build_recommendation(
    score: float,
    trend: str,
    sleep_hits: int,
    distress_hits: int,
    withdrawal_hits: int,
) -> str:
    if score >= 70:
        return (
            "Your recent patterns suggest you may be approaching a difficult period. "
            "Please consider reaching out to a mental health professional or a trusted person today. "
            "If you are having thoughts of self-harm, please contact a crisis helpline immediately."
        )
    if score >= 50:
        parts = [
            "Your stress indicators have been rising. Suggested micro-plan for today:"
        ]
        if sleep_hits >= 2:
            parts.append("• Try a 15-minute Progressive Muscle Relaxation session before bed tonight.")
        if distress_hits >= 2:
            parts.append("• Write a brief thought record to challenge one negative thought pattern.")
        if withdrawal_hits >= 2:
            parts.append("• Send one short, friendly message to someone you trust — connection helps.")
        parts.append("• Try box breathing (4-4-4-4) for 5 minutes when you feel overwhelmed.")
        parts.append("• Consider booking an appointment with a counsellor this week.")
        return "\n".join(parts)
    if score >= 30:
        return (
            "You have shown some signs of stress this week. "
            "A few small steps that may help: take a short walk outside today, "
            "try a grounding exercise if you feel anxious, and aim for a consistent bedtime this week."
        )
    return (
        "Your mood patterns look relatively stable. "
        "Keep up your current self-care routine — consistent sleep, movement, and connection matter."
    )
