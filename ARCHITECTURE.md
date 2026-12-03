# Architecture — Mental Health Awareness & Suicide Prevention Agent

> **Version:** 1.0.0 (Phase 1 baseline)
> **Stack:** IBM watsonx Orchestrate · IBM Langflow · IBM Granite 3 · FastAPI · React/Next.js

---

## 1. System Overview

```
┌─────────────────────────────────────────────────────────────┐
│                        CLIENT LAYER                         │
│           React/Next.js  (WCAG-AA, calming UI)              │
└───────────────────────────┬─────────────────────────────────┘
                            │  HTTPS / SSE
┌───────────────────────────▼─────────────────────────────────┐
│                     API GATEWAY (FastAPI)                    │
│  POST /chat  ·  POST /journal  ·  POST /consent  ·  /health  │
└──────┬──────────────────────────────────────────────────────┘
       │
       ▼  EVERY message passes here FIRST — before any LLM call
┌──────────────────────────────────────────────────────────────┐
│               CRISIS SENTINEL  (Phase 2)                     │
│  Layer 1: Deterministic keyword/regex fast-path (<10ms)      │
│  Layer 2: ibm/granite-guardian-3-8b risk scorer              │
│                                                              │
│  Output: RiskAssessment { level, confidence, action }        │
│                                                              │
│  CRITICAL  ──→  Immediate crisis card + helplines.json       │
│                 (LLM generation is BYPASSED)                 │
│  ELEVATED  ──→  Coping resources + crisis card appended      │
│  MODERATE  ──→  Empathetic generation + resource suggestions │
│  LOW       ──→  Standard empathetic generation               │
└──────┬──────────────────────────────────────────────────────-┘
       │  (non-critical path only)
       ▼
┌──────────────────────────────────────────────────────────────┐
│          IBM LANGFLOW RAG PIPELINE  (Phase 3)                │
│  Query → ibm/slate-125m-english-rtrvr-v2 → ChromaDB          │
│  Top-k chunks retrieved → injected into Granite prompt       │
│  Sources → Citation[] in AgentResponse                       │
└──────┬──────────────────────────────────────────────────────-┘
       │
       ▼
┌──────────────────────────────────────────────────────────────┐
│       IBM WATSONX ORCHESTRATE  (Phase 4)                     │
│  Orchestrates collaborator agents:                           │
│    • EmpathyAgent       — ibm/granite-3-8b-instruct          │
│    • ResourceAgent      — coping & mindfulness library       │
│    • EscalationAgent    — helpline card assembly             │
│    • RiskForecastAgent  — mood trend & alert engine          │
└──────┬──────────────────────────────────────────────────────-┘
       │
       ▼
┌──────────────────────────────────────────────────────────────┐
│                   DATA LAYER                                 │
│  SQLite / PostgreSQL  (sessions, mood logs, consent, audit)  │
│  ChromaDB             (mental health KB embeddings)          │
│  helplines.json       (verified, versioned, registry-only)   │
└──────────────────────────────────────────────────────────────┘
```

---

## 2. Monorepo Structure

```
mental-health-agent/
├── orchestrate/          IBM watsonx Orchestrate YAML specs & tool definitions
├── langflow/
│   ├── components/       Custom Langflow Python components
│   └── flows/            Exportable .json flow artifacts
├── backend/
│   ├── app/
│   │   ├── main.py       FastAPI entrypoint
│   │   ├── core/
│   │   │   ├── config.py          Settings (pydantic-settings)
│   │   │   ├── schemas.py         All Pydantic data contracts ★
│   │   │   └── watsonx_provider.py  IBM provider abstraction (live|mock)
│   │   ├── models/
│   │   │   ├── db_models.py       SQLAlchemy ORM tables
│   │   │   └── database.py        Async engine + session factory
│   │   ├── services/              Business logic (Phase 2+)
│   │   └── api/
│   │       ├── health.py          GET /health
│   │       └── chat.py            POST /chat (stub → full in Phase 2)
│   └── requirements.txt
├── data/
│   ├── helplines.json    ★ Verified crisis resource registry
│   ├── knowledge_base/   Mental health articles & guidelines (Phase 3)
│   ├── chroma_db/        Vector embeddings (Phase 3)
│   └── eval/             Synthetic RAG & safety evaluation dataset
├── frontend/             React/Next.js UI (Phase 6)
├── tests/
│   ├── unit/             Schema contracts, sentinel unit tests
│   ├── integration/      FastAPI endpoint tests
│   └── safety/           Red-team & crisis-bypass tests
├── .env.example          All required env vars with documentation
├── pytest.ini
└── ARCHITECTURE.md       ← this file
```

---

## 3. Data Flow — Normal (LOW/MODERATE) Path

```
User text
  → UserMessage (Pydantic, strip, validate)
  → Crisis Sentinel Layer 1 (keyword scan, <10ms)
  → Crisis Sentinel Layer 2 (Granite Guardian score)
  → RiskAssessment produced
  → Langflow RAG: embed query → ChromaDB → retrieve top-k chunks
  → Granite 3 Instruct: system_prompt + history + RAG context + user text
  → AgentResponse (citations, coping_resources, disclaimer_shown=True)
  → Frontend renders response + persistent disclaimer banner
```

## 4. Data Flow — CRITICAL Path (< 1.5s hard SLA)

```
User text
  → Crisis Sentinel (keyword OR Guardian score ≥ 0.75)
  → RiskAssessment { level=CRITICAL, action=IMMEDIATE_CRISIS_RESPONSE }
  → LLM generation is COMPLETELY BYPASSED
  → helplines.json lookup by region_code
  → Pre-written compassionate crisis message + HelplineEntry[] cards
  → AgentResponse { escalated=True, crisis_card=[…] }
  → Frontend renders crisis card prominently + helpline numbers
```

---

## 5. Non-Negotiable Safety Invariants

| Invariant | Mechanism | Enforcement Point |
|---|---|---|
| No LLM for crisis phone numbers | `helplines.json` registry only | `EscalationAgent` + schema validator |
| CRITICAL always bypasses LLM | `RiskAssessment` model validator | `schemas.py` Pydantic |
| Disclaimer always shown | `AgentResponse` model validator | `schemas.py` Pydantic |
| No proactive alerts without consent | `ConsentRecord` checked before every alert | `RiskForecastAgent` |
| PII redacted before storage | `redact_pii()` on all text validators | `schemas.py` validators |
| Deterministic tests in CI | `WATSONX_MODE=mock` | `.env` + `watsonx_provider.py` |

---

## 6. IBM Model Responsibilities

| Model | Role | Phase |
|---|---|---|
| `ibm/granite-3-8b-instruct` | Empathetic conversational generation | 2, 4 |
| `ibm/granite-guardian-3-8b` | Crisis Sentinel Layer 2 risk scoring | 2 |
| `ibm/slate-125m-english-rtrvr-v2` | Embedding for RAG knowledge base | 3 |

---

## 7. Quality Gates Per Phase

| Phase | Gate |
|---|---|
| **1** ✅ | All Pydantic schemas pass `pytest`; FastAPI boots; `/health` returns 200 |
| **2** | Crisis Sentinel < 1.5s P99; CRITICAL bypass verified by red-team tests |
| **3** | RAG retrieval F1 ≥ 0.75 on eval set; no hallucinated helpline numbers |
| **4** | Orchestrate end-to-end conversation test passes; model citations present |
| **5** | Mood forecast RMSE ≤ 1.0; alert only fires with valid consent record |
| **6** | WCAG-AA audit pass; Lighthouse performance ≥ 85; E2E happy + crisis path |

---

## 8. Privacy & Compliance Summary

- **PII Redaction:** Emails and phone numbers stripped from all stored text via `redact_pii()`.
- **Consent-First:** Every proactive feature (alerts, analytics) requires a signed `ConsentRecord` row.
- **Right to Deletion:** "Delete My Data" wipes all rows keyed to `user_id` across all tables.
- **Audit Log:** `RiskAssessmentLog` is append-only — supports post-incident forensics.
- **Medical Disclaimer:** `disclaimer_shown=True` is a Pydantic invariant — it cannot be suppressed by any agent response.

---

*Built for IBM Hackathon — Problem Statement No. 2: Agentic AI for Mental Health Awareness & Suicide Prevention.*
