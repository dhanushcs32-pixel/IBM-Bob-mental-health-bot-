// Shared TypeScript types — mirrors backend Pydantic schemas

export type RiskLevel = "LOW" | "MODERATE" | "ELEVATED" | "CRITICAL";
export type AlertTier = "NONE" | "WATCH" | "WARN" | "ACT";
export type Trend = "IMPROVING" | "STABLE" | "WORSENING" | "VOLATILE";
export type JournalMood = "VERY_LOW" | "LOW" | "NEUTRAL" | "GOOD" | "VERY_GOOD";
export type ConsentScope =
  | "MOOD_TRACKING"
  | "STRESS_ALERTS"
  | "TRUSTED_CONTACT_ALERTS"
  | "ANONYMOUS_ANALYTICS";

export interface HelplineEntry {
  name: string;
  region_code: string;
  phone: string | null;
  sms_number: string | null;
  chat_url: string | null;
  available: string;
  language: string[];
  notes: string | null;
}

export interface Citation {
  source_id: string;
  title: string;
  url: string | null;
  relevance_score: number;
}

export interface AgentResponse {
  response_id: string;
  session_id: string;
  message_id: string;
  text: string;
  risk_level: RiskLevel;
  escalated: boolean;
  crisis_card: HelplineEntry[] | null;
  citations: Citation[];
  coping_resources: string[];
  disclaimer_shown: boolean;
  model_id: string;
  latency_ms: number | null;
  created_at: string;
}

export interface ChatMessage {
  id: string;
  role: "user" | "assistant";
  text: string;
  risk_level?: RiskLevel;
  citations?: Citation[];
  coping_resources?: string[];
  crisis_card?: HelplineEntry[] | null;
  timestamp: string;
}

export interface ForecastResponse {
  score: number;
  trend: Trend;
  alert_tier: AlertTier;
  drivers: string[];
  recommendation: string;
  window_days: number;
}

export interface MoodEntry {
  date: string;        // ISO date string
  score: number;       // 1–5
  tags: string[];
  mood?: JournalMood;
  note?: string;
}

export interface ConsentStatusItem {
  scope: ConsentScope;
  granted: boolean;
  revoked_at: string | null;
}
