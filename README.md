<<<<<<< HEAD
# SNOC Agentic AI — LangGraph Workflow

AI-driven workflow that automates customer support requests from email using LangGraph orchestration. Each email passes through 19 specialized nodes backed by 4 external tools with deterministic business rules and human escalation fallback.

> **Delivery target: Djezzy.** Djezzy runs its own Active Directory, email platform, PostgreSQL, real SNOC platform and AI servers. Integration happens in the tool layer + configuration only — see `architecture.md` → **Djezzy Integration** and `DOCUMENTATION.md` → §3.4.

## Architecture

```
┌─────────────────────────────────────────────────────────────┐
│                    Self-Hosted (soon)                       │
│                                                             │
│  ┌──────────────────────┐   ┌─────────────────────────┐    │
│  │  Email Ingestion +   │   │   SNOC Mock Backend     │    │
│  │  LangGraph Workflow  │   │  (FastAPI + SQLAlchemy)  │    │
│  │  (supervisord)       │   │  Port 8080               │    │
│  │  Port 8000           │   │                          │    │
│  └──────┬───────────────┘   └──────────┬───────────────┘    │
│         │                              │                    │
└─────────┼──────────────────────────────┼────────────────────┘
          │                              │
          ▼                              ▼
┌─────────────────────┐       ┌─────────────────────┐
│  Gmail (snoc.inbox  │       │  LLM (future:       │
│  @gmail.com)        │       │  Majesteye local)   │
│  IMAP poll 120s     │       │  Currently: Gemini  │
│  SMTP send          │       └─────────────────────┘
└─────────────────────┘
          │
          ▼
┌──────────────────────────────────┐
│  PostgreSQL                      │
│  Currently: Supabase (cloud)     │
│  Future: Majesteye hosted        │
│  (emails, accounts, operations)  │
└──────────────────────────────────┘
```

### Components

| Component | Technology | Deployment | Status |
|-----------|------------|------------|--------|
| Email Ingestion | Python + IMAP + FastAPI | Local (Djezzy self-hosted at delivery) | ✅ Running |
| LangGraph Workflow | Python + LangGraph | Local (Djezzy self-hosted at delivery) | ✅ Running |
| SNOC Mock Backend | FastAPI + SQLAlchemy | Local (replaced by real SNOC at Djezzy) | ✅ Running |
| Frontend Dashboard | React 19 + TypeScript + Vite | Local (Djezzy self-hosted at delivery) | ✅ Running |
| Database | PostgreSQL | Supabase (cloud) — migrating to Djezzy | ✅ Live |
| LLM Extraction | Gemini or local OpenAI-compatible endpoint | Cloud API — Djezzy AI servers at delivery | ✅ Live |

## Project Structure

```
S-NOC complaints segmentaion/
├── .opencode/                  # OpenCode agent framework
├── ingestion/                  # Email Ingestion Service
│   ├── api.py                  # FastAPI REST API (/ingest, /health)
│   ├── config.py               # Config (.env loading)
│   ├── db.py                   # PostgreSQL (psycopg2)
│   ├── email_reader.py         # IMAP Gmail polling & parsing
│   ├── listener.py             # Polling loop (POLL_INTERVAL)
│   ├── main.py                 # Entry point (--mode listen|api|both)
│   ├── requirements.txt        # psycopg2, fastapi, uvicorn, pydantic
│   └── Dockerfile              # Container for ingestion service
├── workflow/                   # LangGraph Workflow
│   ├── graph.py                # 19-node StateGraph with conditional edges
│   ├── main.py                 # Worker loop: polls DB, invokes graph
│   ├── state.py                # WorkflowState TypedDict (19 fields)
│   ├── config/settings.py      # Config (DATABASE_URL, LLM, SNOC, SMTP, etc.)
│   ├── db/
│   │   ├── connection.py       # psycopg2 singleton (autocommit)
│   │   └── queries.py          # All SQL (fetch_pending, updates)
│   ├── logging/logger.py       # Structured JSONL dual-output logging
│   ├── nodes/                  # 19 workflow nodes (one file each)
│   │   ├── load_incoming_email.py
│   │   ├── verify_whitelist.py
│   │   ├── persist_whitelist_status.py
│   │   ├── check_reply.py
│   │   ├── resolve_parent_email.py
│   │   ├── load_parent_request.py
│   │   ├── check_reply_limit.py
│   │   ├── extract_request_data.py
│   │   ├── validate_request.py
│   │   ├── persist_validation_results.py
│   │   ├── send_feedback_email.py
│   │   ├── send_reply_email.py
│   │   ├── send_notification_email.py
│   │   ├── vpn_handler.py
│   │   ├── otp_handler.py
│   │   ├── password_reset_handler.py
│   │   ├── account_unlock_handler.py
│   │   ├── escalate_request.py
│   │   └── persist_final_status.py
│   ├── tools/                  # 4 external integrations (Djezzy swap point)
│   │   ├── ad_service.py         # CSV-based AD mock
│   │   ├── snoc_service.py       # SNOC REST API client
│   │   ├── gmail_service.py      # SMTP email sender
│   │   └── extraction_llm.py     # Gemini / local LLM extraction
│   └── chat/                   # Chat assistant (ReAct + proactive alerts)
│       ├── chat_graph.py / chat_nodes.py / chat_service.py
│       ├── chat_state.py / chat_tools.py
│       ├── database.py / models.py
│       ├── proactive_engine.py / snoc_service.py
├── snoc_platform/
│   ├── backend/                # Mock SNOC Platform API
│   │   ├── main.py             # FastAPI app (6 routers)
│   │   ├── models.py           # SQLAlchemy (SNOCAccount, SNOCOperation)
│   │   ├── schemas.py          # Pydantic schemas
│   │   ├── routers/            # accounts, vpn, otp, unlock, password, escalate
│   │   ├── services/snoc_service.py  # Business logic
│   │   ├── Dockerfile          # Container (port 8080)
│   │   └── requirements.txt
│   └── frontend/               # React Dashboard (not deployed)
│       ├── src/                # React 19 + TypeScript + Tailwind
│       ├── Dockerfile          # Multi-stage build (nginx:alpine)
│       └── nginx.conf          # SPA routing config
├── tests/                      # Pytest suite (400+ tests)
│   ├── conftest.py             # Mocks DB connection globally
│   ├── fixtures/sample_emails.py
│   ├── test_backend/
│   ├── test_infrastructure/
│   ├── test_nodes/
│   └── test_tools/
├── data/ad_whitelist.csv       # Mock AD whitelist
├── docs/                       # Datasets, notebooks, analysis
├── logs/                       # Runtime runtime logs (JSONL)
├── .env                        # Production credentials
├── .env.example                # Template
├── docker-compose.yml          # Local dev: 3 services
├── Dockerfile                  # Root: bundles ingestion + workflow
├── requirements.txt            # Workflow deps (langgraph, genai, etc.)
├── supervisord.conf            # Process manager for combined container
└── AGENTS.md                   # OpenCode agent definitions
```

## Deployment

### Current Status

All services run **locally** for now. Self-hosted deployment is planned.

The root Dockerfile bundles both `ingestion` and `workflow` under supervisord in one container. The backend is a separate service.

### Local Development

```bash
# Start all services
docker-compose up -d

# Or start individually:

# 1. SNOC mock backend
cd snoc_platform/backend
uvicorn main:app --host 0.0.0.0 --port 8080 --reload

# 2. Ingestion API (manual testing)
python -m ingestion.main --mode api

# 3. Workflow worker (set SNOC_BASE_URL first)
export SNOC_BASE_URL=http://localhost:8080
python -m workflow.main

# 4. Frontend (separate terminal)
cd snoc_platform/frontend
npm install
npm run dev
```

### Environment Variables

```env
# Gmail IMAP Credentials
GMAIL_EMAIL=snoc.inbox@gmail.com
GMAIL_APP_PASSWORD=your-app-password

# PostgreSQL
# Currently: Supabase cloud
# Future: Djezzy-hosted PostgreSQL
DATABASE_URL=postgresql://user:password@host:port/database

# Team
VERSION=nacer              # Used in worker for query scoping
TEAM_VERSIONS=nacer,amira,meriem,alaa,lamia

# Polling
POLL_INTERVAL=120

# LLM
# Currently: Google Gemini
# Future: Djezzy AI servers (OpenAI-compatible endpoint)
GEMINI_API_KEY=your-gemini-api-key
USE_LOCAL_LLM=false
# LOCAL_LLM_URL=http://gz-llm-host:8000/v1 (Djezzy delivery)
# LOCAL_LLM_MODEL=model-name-on-gz-ai-server
# LOCAL_LLM_API_KEY=your-key

# SNOC Backend
# Currently: mock backend; Future: real Djezzy SNOC
SNOC_BASE_URL=http://localhost:13099
SNOC_API_KEY=snoc-mock-key-123

# SMTP (optional, defaults from GMAIL_*)
SMTP_HOST=smtp.gmail.com
SMTP_PORT=587
SMTP_USERNAME=
SMTP_PASSWORD=
MAIL_FROM=noreply@snoc.dz

# Logging
LOG_LEVEL=INFO
```

## LangGraph Workflow

### Graph Topology

```
START → load_incoming_email → verify_whitelist → persist_whitelist_status
                                                      │
                                          ┌───────────┴───────────┐
                                     authorized               not_authorized
                                          │                       │
                                     check_reply            escalate_request → send_notification_email → send_reply_email → persist_final_status
                                      │       │                                      │
                                new_request  reply                                  END
                                      │       │
                                      │   resolve_parent_email
                                      │       │
                                      │   load_parent_request
                                      │       │
                                      │   check_reply_limit
                                      │    │           │
                                      │   ok      exceeded
                                      │    │           │
                                      └────┘      escalate...
                                         │
                                    extract_request_data
                                      │       │
                                  success    failure
                                      │       │
                                  validate    escalate...
                                      │
                                persist_validation_results
                              /   |    |    |    |    \
                            vpn otp pwd  unlock fbck escalate
                             │    │    │    │    │      │
                             └────┴────┴────┴────┘      │
                                  │                     │
                          send_reply_email              │
                                  │                     │
                          persist_final_status ←─────────┘
                                  │
                                 END
```

### Nodes (19)

| Node | Responsibility |
|------|----------------|
| `load_incoming_email` | Read email from DB, initialize state |
| `verify_whitelist` | Check sender against AD whitelist |
| `persist_whitelist_status` | Write whitelist + region to DB |
| `check_reply` | Classify: new request vs reply |
| `resolve_parent_email` | Verify parent email exists |
| `load_parent_request` | Inherit validated fields from parent |
| `check_reply_limit` | Enforce reply limit (`_REPLY_LIMIT = 3`; the 3rd reply escalates) |
| `extract_request_data` | LLM extraction of missing fields |
| `validate_request` | Deterministic business rule validation |
| `persist_validation_results` | Write extracted fields + feedback to DB |
| `send_feedback_email` | Request missing info from requester |
| `send_reply_email` | Send terminal notification |
| `vpn_handler` | Execute VPN creation via SNOC API |
| `otp_handler` | Execute OTP update via SNOC API |
| `password_reset_handler` | Execute password reset via SNOC API |
| `account_unlock_handler` | Execute account unlock via SNOC API |
| `escalate_request` | Create escalation ticket in SNOC |
| `send_notification_email` | Email all supervisors (`data/supervisors.csv`) after escalation |
| `persist_final_status` | Write final status to DB |

### Tools (4)

| Tool | Type | Integration |
|------|------|-------------|
| `ad_service.py` | Mock | CSV-based AD whitelist |
| `snoc_service.py` | HTTP | SNOC REST API (mock) |
| `gmail_service.py` | SMTP | Gmail outbound email |
| `extraction_llm.py` | LLM | Google Gemini field extraction |

## Request Types & Validation

| Type | Required Fields | Optional |
|------|----------------|----------|
| VPN | request_type, pos_code (8 digits), pos_name, region | otp_number, error_message |
| OTP Update | request_type, pos_code (8 digits), otp_number (9 digits) | pos_name, region, error_message |
| Password Reset | request_type, pos_code (8 digits) | pos_name, region, error_message |
| Unlock Account | request_type, pos_code (8 digits) | pos_name, region, error_message |

## Database Schema (Supabase)

### `emails` table

| Column | Type | Notes |
|--------|------|-------|
| email_id | UUID PK | |
| requester_email | VARCHAR(255) NOT NULL | |
| subject | TEXT NOT NULL | |
| body | TEXT NOT NULL | |
| raw_email | JSONB | Original MIME |
| timestamp | TIMESTAMPTZ | DEFAULT NOW() |
| status | VARCHAR(20) | received/processing/completed/escalated/failed |
| reply_to | UUID | NULL for new requests |
| replies_count | INTEGER | DEFAULT 0 |
| region | VARCHAR(100) | From AD whitelist |
| whitelisted | BOOLEAN | DEFAULT FALSE |
| request_type | VARCHAR(50) | VPN, OTP Update, Password Reset, Unlock Account |
| pos_code | VARCHAR(8) | 8 digits |
| pos_name | VARCHAR(255) | |
| otp_number | VARCHAR(20) | 9 digits (normalized) |
| error_message | TEXT | |
| feedback | TEXT | |

### `snoc_accounts` (backend)

`id`, `pos_code`, `pos_name`, `region`, `phone`, `email`, `password_hash`, `status`, `created_at`, `updated_at`

### `snoc_operations` (audit log)

`id`, `account_id`, `operation_type`, `details` (JSONB), `performed_by`, `status`, `created_at`

## Test via API

```bash
# Start services locally first, then:

# VPN request
curl -X POST http://localhost:8000/ingest \
  -H "Content-Type: application/json" \
  -d '{"requester_email":"animateur@djezzy.dz","subject":"VPN Access","body":"Need VPN for POS 12345678"}'

# OTP Update
curl -X POST http://localhost:8000/ingest \
  -H "Content-Type: application/json" \
  -d '{"requester_email":"tech.dz@djezzy.dz","subject":"OTP Update","body":"Change OTP for POS 87654321 to 0572807755"}'

# Unlock Account
curl -X POST http://localhost:8000/ingest \
  -H "Content-Type: application/json" \
  -d '{"requester_email":"support@djezzy.dz","subject":"Unlock Account","body":"Unlock POS 11223344"}'

# Password Reset
curl -X POST http://localhost:8000/ingest \
  -H "Content-Type: application/json" \
  -d '{"requester_email":"operator@djezzy.dz","subject":"Password Reset","body":"Reset POS 99887766"}'

# Health check
curl http://localhost:8000/health
```

## Tests

```bash
pytest                       # Run all tests (400+)
pytest -m "not slow"         # Skip real API calls
pytest tests/test_nodes/     # Node-specific tests
pytest tests/test_backend/   # Backend API tests
```

## Key Features

- **Event-driven**: Ingester polls email inbox → inserts to DB → worker picks up via `FOR UPDATE SKIP LOCKED`
- **Deterministic validation**: 8-digit POS codes, 9-digit OTP numbers, request type enum
- **OTP normalization**: `0572807755` → `572807755`, `+213572807755` → `572807755`
- **Reply handling**: Up to 2 replies (3rd escalates), preserves validated fields from parent request
- **Structured JSONL logging**: Every node emits structured logs with `workflow_id` for traceability
- **Human escalation**: Non-whitelisted senders, extraction failures, too many replies, system errors
- **Concurrency-safe**: DB-level `FOR UPDATE SKIP LOCKED` for horizontal worker scaling
- **Rate-limited extraction**: Fixed-window limiter (15 req/min) for Gemini API calls with exponential backoff
- **LLM provider agnostic**: Supports local LLMs via OpenAI-compatible endpoints (e.g. Djezzy AI servers with `USE_LOCAL_LLM=true`)

## Planned Migrations (Djezzy delivery)

| Component | Current | Target (Djezzy) |
|-----------|---------|-------------|
| Database | Supabase PostgreSQL | Djezzy-hosted PostgreSQL |
| LLM | Google Gemini | Djezzy AI servers (OpenAI-compatible endpoint) |
| Active Directory | CSV mock | Real Djezzy Active Directory (LDAP / Graph API) |
| Email | Gmail demo inbox | Djezzy corporate email platform |
| SNOC | Mock backend | Real Djezzy SNOC platform |
| Hosting | Local / docker-compose | Self-hosted on Djezzy servers |

## Resources

| Resource | URL |
|----------|-----|
| GitHub | `https://github.com/nacermissouni23/S-NOC-complaints-segmentaion` |
| Gmail | `snoc.inbox@gmail.com` |

## Development Rules

| Rule | Why |
|------|-----|
| Do NOT modify `ingestion/`, `schema/`, `migrations/` | Shared infrastructure |
| Do NOT modify `.env` | Credentials already configured |
| Work in `workflow/nodes/` or `workflow/tools/` | Each team member owns their files |
| One node file = one function = one responsibility | Keeps graph modular |
| One tool file = one integration | Keeps external calls isolated |
| Commit on your feature branch | Don't push to `main` directly |
=======
# S-NOC-Complaints-segmentation
>>>>>>> 4d71407ebba7be49d65fea7207dd6faa816fc625
