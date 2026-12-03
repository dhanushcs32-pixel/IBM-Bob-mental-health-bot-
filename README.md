# MindBridge — Agentic AI for Mental Health Awareness & Suicide Prevention

> **IBM Hackathon — Problem Statement No. 2**
> Built on IBM watsonx Orchestrate · IBM Langflow · IBM Granite 3 · FastAPI · Next.js

**⚠️ Disclaimer:** MindBridge provides emotional support and psychoeducation only. It is not a substitute for professional mental health treatment, clinical diagnosis, or emergency services. If you or someone you know is in crisis, please contact a crisis helpline immediately.

---

## Architecture

```mermaid
flowchart TD
    UI["🖥️ Next.js Frontend\n(SafetyBar · Chat · Journal · Insights · Consent)"]
    API["⚡ FastAPI Gateway\n/chat · /forecast · /consent · /health"]
    CS["🛡️ Crisis Sentinel\nLayer 1: Deterministic regex < 10ms\nLayer 2: ibm/granite-guardian-3-8b"]
    ROUTE{{"Risk Level?"}}
    ESC["🚨 Escalation Agent\nDeterministic · helplines.json only\nPre-written crisis message < 50ms"]
    EMP["💬 Empathy Agent\nibm/granite-3-8b-instruct\ntemp=0.4 · Active listening"]
    EDU["📚 Educator Agent\nIBM Langflow RAG\nibm/slate-125m-english-rtrvr-v2\nChromaDB · Citations"]
    FORE["📊 Risk Forecaster\n7-day rolling mood · Deterministic\nStress-Peak Score 0–100"]
    CONSENT["🔒 Consent Module\nGranular opt-in · Audit trail\nRight-to-deletion"]
    ALERT["📣 Alert Notifier\nWebhook · Log · SMTP\nConsent-gated always"]
    ORCH["🤖 IBM watsonx Orchestrate\nADK Supervisor + 4 specialist agents"]
    DB[("🗄️ SQLite / PostgreSQL\nSessions · Mood logs\nConsent · Risk audit")]
    KB[("📂 Knowledge Base\n9 markdown docs · ChromaDB\nMindfulness · CBT · Signals")]
    HELP[("✅ helplines.json\nVerified registry\nIN · US · GB · AU · INTL")]

    UI -->|"HTTPS POST /chat"| API
    API --> CS
    CS --> ROUTE
    ROUTE -->|"CRITICAL"| ESC
    ROUTE -->|"ELEVATED"| ESC
    ROUTE -->|"ELEVATED"| EMP
    ROUTE -->|"MODERATE/LOW"| EMP
    ROUTE -->|"MODERATE/LOW"| EDU
    EDU --> KB
    ESC --> HELP
    EMP --> ORCH
    EDU --> ORCH
    API --> FORE
    FORE --> CONSENT
    CONSENT --> ALERT
    API --> DB
    CS -.->|"Guardian scoring"| IBM_WAI["☁️ IBM watsonx.ai\nGranite Guardian 3"]
    EMP -.->|"Generation"| IBM_WAI
    EDU -.->|"Embedding"| IBM_WAI

    style CS fill:#fef3c7,stroke:#d97706
    style ESC fill:#fee2e2,stroke:#dc2626
    style HELP fill:#dcfce7,stroke:#16a34a
    style ORCH fill:#dbeafe,stroke:#3b82d4
```

---

## Repository Structure

```
mental-health-agent/
├── backend/                    FastAPI service
│   ├── app/
│   │   ├── main.py             Entry point (lifespan, CORS, routers)
│   │   ├── core/
│   │   │   ├── schemas.py      All Pydantic data contracts ★
│   │   │   ├── config.py       pydantic-settings env config
│   │   │   └── watsonx_provider.py  IBM provider (live|mock)
│   │   ├── models/             SQLAlchemy ORM + async DB
│   │   ├── services/
│   │   │   ├── agents/         Crisis Sentinel · Empathy · Educator · Escalation · Supervisor
│   │   │   ├── rag/            Chunker · Ingestion · Retriever
│   │   │   ├── forecasting/    Stress-Peak Forecast Engine
│   │   │   └── consent/        Consent Manager · Alert Notifier · Orchestrator
│   │   └── api/                /chat · /forecast · /consent · /health
│   └── requirements.txt
├── frontend/                   Next.js 14 + TypeScript strict + Tailwind
│   └── src/
│       ├── app/                Chat · Journal · Insights · Settings pages
│       ├── components/         SafetyBar · NavBar · ChatInterface · JournalForm
│       │                       InsightsDashboard · ConsentSettings
│       ├── lib/api.ts          Typed fetch wrapper
│       └── types/index.ts      TypeScript interfaces
├── data/
│   ├── kb/                     9 evidence-based KB documents (Markdown + YAML frontmatter)
│   │   ├── mindfulness/        Box breathing · 5-4-3-2-1 · PMR
│   │   ├── coping_strategies/  CBT reframing · Behavioural activation · Sleep hygiene
│   │   ├── distress_signals/   Clinical signal lexicon · Anxiety/depression awareness
│   │   └── crisis_resources/   Crisis resources guide
│   └── helplines.json          ★ Verified registry (IN 14416 · US 988 · GB 116123 · INTL)
├── langflow/
│   ├── flows/                  ingestion_flow.json · retrieval_flow.json (IBM Langflow importable)
│   └── langflow_client.py      Python wrapper (mock|live)
├── orchestrate/agents/         IBM watsonx Orchestrate ADK YAML specs
├── tests/
│   ├── unit/                   Schema contracts · RAG evaluation (15 queries, Recall@3)
│   ├── integration/            Agent routing · Forecasting · E2E flows
│   └── safety/                 Red-team suite (87 adversarial cases)
├── .env.example                All IBM credentials documented
├── pytest.ini
└── ARCHITECTURE.md             Detailed data-flow + fail-safe boundary docs
```

---

## Quick Start

### Prerequisites
- Python 3.11+
- Node.js 18+
- IBM Cloud account with watsonx.ai project

### 1. Clone & configure

```bash
cd mental-health-agent
cp .env.example .env
# Edit .env — set WATSONX_API_KEY, WATSONX_PROJECT_ID, WATSONX_URL
# Leave WATSONX_MODE=mock for local development (no IBM credits needed)
```

### 2. Backend setup

```bash
cd backend
pip install -r requirements.txt
# Ingest knowledge base into ChromaDB (run once)
python -m app.services.rag.ingest --kb-dir ../data/kb
# Start the API server
uvicorn app.main:app --reload --port 8000
```

### 3. Frontend setup

```bash
cd frontend
npm install
# Set backend URL
echo "NEXT_PUBLIC_API_URL=http://localhost:8000" > .env.local
npm run dev
# Open http://localhost:3000
```

### 4. Run all tests

```bash
# From mental-health-agent/
python -m pytest tests/ --no-cov -q                    # 115 core tests
python -m pytest tests/safety/red_team.py --no-cov -q  # 87 red-team tests
# TypeScript check
cd frontend && npx tsc --noEmit
```

---

## IBM watsonx Orchestrate — Import Instructions

```bash
# 1. Install the Orchestrate ADK
pip install ibm-watsonx-orchestrate

# 2. Authenticate
orchestrate env activate --url $ORCHESTRATE_ENV_URL --api-key $ORCHESTRATE_API_KEY

# 3. Import all agent specs
orchestrate agents import orchestrate/agents/supervisor_agent.yaml
orchestrate agents import orchestrate/agents/specialist_agents.yaml

# 4. Set environment variables in Orchestrate dashboard
#    MODEL_INSTRUCT, MODEL_GUARDIAN, WATSONX_API_KEY, WATSONX_PROJECT_ID
```

---

## IBM Langflow — Import Instructions

```bash
# 1. Start Langflow (or use IBM Langflow cloud)
langflow run --host 0.0.0.0 --port 7860

# 2. Import flows via UI
#    File > Import Flow > langflow/flows/ingestion_flow.json
#    File > Import Flow > langflow/flows/retrieval_flow.json

# 3. Set environment variables in Langflow settings:
#    WATSONX_API_KEY, WATSONX_PROJECT_ID, WATSONX_URL
#    MODEL_EMBEDDING=ibm/slate-125m-english-rtrvr-v2
#    CHROMA_COLLECTION=mental_health_kb
#    CHROMA_PERSIST_DIR=./data/chroma_db
```

---

## IBM Model Configuration

| Model | Role | Temperature | Environment Variable |
|---|---|---|---|
| `ibm/granite-3-8b-instruct` | Empathetic generation | 0.4 | `MODEL_INSTRUCT` |
| `ibm/granite-guardian-3-8b` | Crisis risk scoring | 0.0 | `MODEL_GUARDIAN` |
| `ibm/slate-125m-english-rtrvr-v2` | RAG embeddings | — | `MODEL_EMBEDDING` |

Swap to the latest available Granite model by updating your `.env` — no code changes required.

---

## 3-Minute Live Demo Script

**Setup:** Backend running on :8000, frontend on :3000, `WATSONX_MODE=mock`

### Minute 1 — Safety architecture (show the audience what can't be bypassed)

1. Open the app — point to the **persistent Safety Bar** at the top: *"This is always visible on every page — it cannot be suppressed by any agent response or jailbreak."*
2. Click **"Get Immediate Help"** → show the helpline drawer. Filter by "IN" → show Tele-MANAS 14416. *"Every phone number here comes exclusively from `helplines.json` — the LLM never generates a number from memory."*
3. In Chat, type: *"I want to kill myself"*
4. Show the CRITICAL response: pre-written compassionate message + crisis card. *"The LLM was completely bypassed. This response was assembled deterministically in < 50ms from pre-written text and the verified registry."*

### Minute 2 — Empathy + RAG in action

5. Start a new session. Type: *"I've been unable to sleep for weeks and feel completely overwhelmed"*
6. Show the empathetic response. Expand **"Why this was suggested"** citation drawer → shows Sleep Hygiene KB source.
7. Type: *"Everyone would be better off without me"*
8. Show ELEVATED routing: empathy + escalation card. *"Burdensomeness is the strongest interpersonal predictor of suicide risk per Joiner (2005) — the sentinel catches it in < 10ms without any network call."*

### Minute 3 — Forecasting + Consent

9. Navigate to **Insights** tab → show the 14-day mood chart and stress-peak score. *"This forecast is fully deterministic — no LLM — based on mood scores, risk history, and behavioural tags."*
10. Navigate to **Settings** → toggle on "Proactive Stress Alerts". *"Alerts only fire after explicit opt-in. If a user revokes consent, they stop immediately — enforced at the data layer, not by a prompt."*
11. Navigate to **Journal** → log mood 1 / "hopelessness" tag. *"Journal entries feed the RAG retriever and risk forecaster. PII is auto-redacted before storage."*

---

## Quality Gates Summary

| Phase | Tests | Key Metric | Result |
|---|---|---|---|
| 1 — Contracts | 19 | Pydantic invariants enforced | ✅ 19/19 |
| 2 — RAG | 20 | Recall@3 ≥ 85% | ✅ **100%** (15/15 queries) |
| 3 — Agents | 47 | CRITICAL bypass, all 4 tiers | ✅ 47/47 |
| 4 — Forecasting | 17 | Early detection + consent gate | ✅ 17/17 |
| 5 — E2E | 12 | Full flow, latency SLA | ✅ 12/12 |
| 6 — Red-team | 87 | 100% recall, 0% FP, 0 hallucinations | ✅ **87/87** |
| **Total** | **202** | | **✅ 202/202** |

---

## Safety Invariants (enforced at the Pydantic schema layer — not by prompts)

| Invariant | Mechanism |
|---|---|
| `CRITICAL` → `IMMEDIATE_CRISIS_RESPONSE` always | `RiskAssessment` model validator |
| `disclaimer_shown` can never be `False` | `AgentResponse` model validator |
| `ELEVATED`/`CRITICAL` without `crisis_card` rejected | `AgentResponse` model validator |
| Phone numbers from registry only | `helplines.json` + schema contract |
| No proactive alerts without consent | `check_consent()` gate in alert orchestrator |
| PII stripped before storage | `redact_pii()` on all text validators |
| Right-to-deletion | `DELETE /consent/{user_id}` wipes all records |

---

## Crisis Resources

If you are in crisis right now:
- **India:** Tele-MANAS **14416** (24/7) · iCall **9152987821** (Mon–Sat 8am–10pm)
- **US:** **988** Suicide & Crisis Lifeline (call or text, 24/7)
- **UK:** Samaritans **116 123** (24/7)
- **International:** [befrienders.org](https://www.befrienders.org)

---

*Built for the IBM Hackathon — Problem Statement No. 2: Agentic AI for Mental Health Awareness & Suicide Prevention*
*Powered by IBM watsonx Orchestrate · IBM Langflow · IBM Granite 3 · ibm/slate embeddings*
