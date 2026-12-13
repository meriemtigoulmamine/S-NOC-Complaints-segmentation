# SNOC Complaints Segmentation — Technical Documentation

## Table of Contents

1. [Project Overview](#1-project-overview)
2. [System Architecture](#2-system-architecture)
3. [Deployment Architecture](#3-deployment-architecture)
4. [Services Overview](#4-services-overview)
5. [Ingestion Service](#5-ingestion-service)
6. [LangGraph Workflow](#6-langgraph-workflow)
7. [Workflow Nodes](#7-workflow-nodes)
8. [Workflow Tools](#8-workflow-tools)
9. [SNOC Backend API](#9-snoc-backend-api)
10. [Frontend Dashboard](#10-frontend-dashboard)
11. [Database Schema](#11-database-schema)
12. [Testing Strategy](#12-testing-strategy)
13. [Environment Variables](#13-environment-variables)
14. [Security Considerations](#14-security-considerations)
15. [Known Issues & Discrepancies](#15-known-issues--discrepancies)
16. [Future Improvements](#16-future-improvements)

---

## 1. Project Overview

**Organization:** Djezzy (Optimum Telecom Algerie)

**Problem:** SNOC support requests (account unlocks, password resets, OTP updates, VPN access) arrive by email to a central mailbox. Outside working hours (5 PM–8 AM, weekends, holidays — over 70% of the week), these requests go unanswered. POS terminals remain non-functional, causing revenue loss.

**Solution:** An AI-driven LangGraph-orchestrated workflow that:
- Polls an email inbox (currently Gmail) every 120s for new requests
- Extracts structured information using an LLM (Gemini, or a local OpenAI-compatible endpoint — the Djezzy AI servers at delivery)
- Validates data using deterministic business rules
- Executes operations via mock SNOC APIs (real Djezzy SNOC at delivery)
- Handles up to 2 reply cycles for missing information (the 3rd reply escalates)
- Escalates to humans for edge cases, notifying supervisors by email
- Includes a dashboard frontend and an AI chat assistant with proactive alerts

**Target success rate:** 90% autonomous resolution.

**Delivery target:** Djezzy — see [Djezzy Integration](#34-gz-integration--what-changes).

---

## 2. System Architecture

### High-Level Flow

```
Gmail Inbox ──IMAP──► Email Ingester ──DB──► Workflow Worker ──API──► SNOC Backend
   ▲                      │                       │                      │
   └──────SMTP────────────┘                       │                      │
                                                    ▼                      │
                                           PostgreSQL ◄──────────────────┘
                                      (Supabase → Majesteye hosted)
```

### Component Diagram

```
┌──────────────────────────────────────────────────────────────────┐
│                   Self-Hosted (planned)                          │
│                                                                  │
│  ┌──────────────────────────────────┐  ┌────────────────────┐   │
│  │  snoc-agent (single container)   │  │  snoc-backend      │   │
│  │                                  │  │  (FastAPI +        │   │
│  │  ┌──────────────────────────┐    │  │   SQLAlchemy)      │   │
│  │  │   supervisord            │    │  │  Port 8080          │   │
│  │  │                          │    │  │                     │   │
│  │  │  [program:ingestion]     │    │  │  GET /health        │   │
│  │  │  priority=100            │    │  │  POST /api/*        │   │
│  │  │  python -m ingestion     │    │  └────────────────────┘   │
│  │  │  .main --mode both       │    │                           │
│  │  │                          │    │                           │
│  │  │  [program:workflow]      │    │                           │
│  │  │  priority=200            │    │                           │
│  │  │  python -m workflow.main │    │                           │
│  │  └──────────────────────────┘    │                           │
│  │  Port 8000                       │                           │
│  └──────────────────────────────────┘                           │
└──────────────────────────────────────────────────────────────────┘
          │                                      │
          ▼                                      ▼
┌─────────────────────┐              ┌──────────────────────────┐
│  Gmail IMAP/SMTP    │              │  LLM (future: Majesteye  │
│  snoc.inbox@gmail   │              │  local; currently Gemini)│
│  .com               │              │  Extraction only         │
└─────────────────────┘              └──────────────────────────┘
          │
          ▼
┌──────────────────────────────────┐
│  PostgreSQL                      │
│  Current: Supabase cloud         │
│  Future: Majesteye hosted        │
└──────────────────────────────────┘
```

### Design Principles

| Principle | Description |
|-----------|-------------|
| Database is source of truth | LangGraph state is temporary; every important update persists to DB |
| Single-responsibility nodes | Each node performs exactly one task |
| LLM for extraction only | Business rules, validation, and routing are deterministic |
| Human escalation fallback | Workflow escalates when automation cannot safely continue |
| Structured logging | Every node emits JSONL logs with workflow_id for traceability |

---

## 3. Deployment Architecture

### 3.1 Current Status

All services run **locally** during development and are containerized with docker-compose. Self-hosted on-premise deployment at **Djezzy** is the delivery target.

| Service | How to Run | Port |
|---------|------------|------|
| Email Ingestion + Workflow | `docker-compose up snoc-agent` or `python -m ingestion.main --mode both` | 8000 (container) → 13098 (host) |
| SNOC Mock Backend | `docker-compose up snoc-backend` or `uvicorn main:app` | 8080 (container) → 13099 (host) |
| Frontend Dashboard | `docker-compose up snoc-frontend` or `npm run dev` | 80 (container) → 13100 (host) |

The root Dockerfile bundles both `ingestion` and `workflow` under supervisord in one container:
1. Uses `python:3.12-slim` base image
2. Installs supervisor via apt
3. Copies requirements.txt, installs Python deps
4. Copies `data/`, `ingestion/`, `workflow/`, `supervisord.conf`
5. Exposes port 8000
6. Entrypoint: `supervisord -c supervisord.conf` (runs ingestion + 3 workflow workers)

### 3.2 Local Development (`docker-compose.yml`)

| Service | Image | Port | Depends |
|---------|-------|------|---------|
| snoc-agent | built from root Dockerfile | 13098→8000 | snoc-backend |
| snoc-backend | built from `snoc_platform/backend/Dockerfile` | 13099→8080 | — |
| snoc-frontend | built from `snoc_platform/frontend/Dockerfile` | 13100→80 | snoc-backend |

All three share `snoc-network` bridge network and read `${ENV_FILE:-.env.prod}`.

**Note:** No PostgreSQL service in docker-compose. Currently uses Supabase cloud (or a local SQLite fallback for the backend/chat layer); future will use Djezzy-hosted PostgreSQL.

### 3.3 Upcoming Infrastructure Changes (Djezzy delivery)

| Component | Current | Target (Djezzy) |
|-----------|---------|-------------|
| Hosting | Local / docker-compose | Self-hosted on Djezzy servers |
| Database | Supabase PostgreSQL (cloud) | Djezzy-hosted PostgreSQL |
| LLM | Google Gemini API (cloud) | Djezzy AI servers (OpenAI-compatible endpoint, `USE_LOCAL_LLM=true`) |
| Active Directory | CSV mock (`data/ad_whitelist.csv`) | Real Djezzy Active Directory (LDAP / Graph API) |
| Email | Gmail demo inbox (IMAP/SMTP) | Djezzy corporate email platform |
| SNOC | Mock backend (`snoc_platform/backend`) | Real Djezzy SNOC platform |

### 3.4 Djezzy Integration — What Changes

The workflow logic (graph, nodes, state, validation) **does not change**. Integration with Djezzy happens in the **external tool layer** and **configuration only**:

| Tool / Component | Change at Djezzy |
|------------------|--------------|
| `workflow/tools/ad_service.py` | Replace CSV lookup with a real AD client (LDAP/Graph). Keep contract `{"whitelisted": bool, "region": str}`. |
| `workflow/tools/gmail_service.py` + `ingestion/email_reader.py` | Point IMAP/SMTP at the Djezzy mail platform (env: `IMAP_SERVER`, `SMTP_HOST`, etc.). |
| `workflow/tools/snoc_service.py` + `snoc_platform/backend` | Replace mock endpoints with real SNOC APIs; map payloads to SNOC field names. Mock stays as dev sandbox. |
| `workflow/tools/extraction_llm.py` | Already dual-provider: set `USE_LOCAL_LLM=true`, `LOCAL_LLM_URL` → Djezzy AI server, `LOCAL_LLM_MODEL` → Djezzy model. No code change. |
| `workflow/chat/` (chat assistant) | Same LLM provider switch applies (Gemini or local endpoint). |
| Database | Change `DATABASE_URL`; Djezzy DBA owns production schema/migrations. |
| Auth | JWT auth already exists in the backend; wire to Djezzy Active Directory SSO for production. |

See `architecture.md` → **Djezzy Integration** for the full mapping and environment table.

### 3.5 CI/CD

**Current state:** No CI/CD pipeline configured.

**Recommended additions:**
- GitHub Actions workflow for automated testing (`pytest`) on PR
- Deployment automation for self-hosted infrastructure
- Linting (ruff, oxlint) in CI
- Container registry with versioned images

---

## 4. Services Overview

| Service | Location | Entry Point | Framework | Purpose |
|---------|----------|-------------|-----------|---------|
| Ingestion | `ingestion/` | `python -m ingestion.main --mode both` | FastAPI + IMAP | Poll email platform, insert to DB, serve REST API |
| Workflow | `workflow/` | `python -m workflow.main` | LangGraph | Process emails through 19-node graph |
| Chat Assistant | `workflow/chat/` | imported by backend | LangGraph + Gemini | Chatbot with tool calling + proactive alerts |
| Backend | `snoc_platform/backend/` | `uvicorn main:app` | FastAPI + SQLAlchemy | Mock SNOC business API + dashboard API + auth |
| Frontend | `snoc_platform/frontend/` | `npm run dev` | React 19 + Vite | Dashboard UI (React Router, role-based) |

---

## 5. Ingestion Service

### Architecture

```
listener.py (thread)
    │
    ├── EmailReader (IMAP poll)
    │   └── email_reader.py
    │
    └── EmailDB (PostgreSQL insert)
        └── db.py

api.py (main thread)
    │
    ├── POST /ingest (manual test injection)
    ├── GET /health (DB connectivity check)
    └── EmailDB (lazy singleton)
```

### Components

| File | Responsibility |
|------|----------------|
| `main.py` | Entry point: `--mode listen` (IMAP only), `api` (REST only), `both` (background listener + foreground API) |
| `listener.py` | Infinite IMAP polling loop with exponential backoff (2s, 4s, 8s capped at 60s), 3 retries |
| `email_reader.py` | IMAP SSL connection, UNSEEN search, RFC822 parsing, MIME body extraction |
| `config.py` | Loads `.env`, exposes typed config constants |
| `api.py` | FastAPI app with `/ingest` and `/health` endpoints |
| `db.py` | psycopg2 wrapper, singleton connection, insert + health check |

### Configuration

| Variable | Default | Required |
|----------|---------|----------|
| `GMAIL_EMAIL` | `snoc.inbox@gmail.com` | No |
| `GMAIL_APP_PASSWORD` | — | **Yes** |
| `IMAP_SERVER` | `imap.gmail.com` | No |
| `IMAP_PORT` | `993` | No |
| `POLL_INTERVAL` | `30` | No |
| `DATABASE_URL` | `None` | No (falls back to individual params) |
| `API_HOST` | `0.0.0.0` | No |
| `API_PORT` | `8000` | No |

### Key Behaviors

- **Thread safety**: In `both` mode, listener thread and API main thread each have their own `psycopg2` connection (connections are not thread-safe)
- **Deduplication**: `email_id` derived from `Message-ID` header, falling back to `uuid.uuid4()`
- **IMAP keepalive**: NOOP sent on each poll cycle
- **Reconnection**: After 3 consecutive poll failures, IMAP connection is re-established
- **Djezzy note**: the same reader works against any IMAP server; point `IMAP_SERVER`/`IMAP_PORT` at the Djezzy mail platform for delivery

---

## 6. LangGraph Workflow

### Overview

The workflow is a `StateGraph` with 19 custom nodes, 6 conditional routing functions, and an `InMemorySaver` checkpointer. It runs as a long-lived worker that polls the database for pending emails.

### State Model (`WorkflowState`)

19 fields in a `TypedDict`:

| Category | Fields |
|----------|--------|
| Identity | `email_id`, `workflow_id` |
| Raw email | `requester_email`, `subject`, `body`, `raw_email`, `timestamp` |
| Extraction | `request_type`, `pos_code`, `pos_name`, `otp_number`, `error_message` |
| Workflow control | `status`, `replies_count` |
| Reply handling | `reply_to` |
| Whitelist | `whitelisted`, `region` |
| Validation | `validation_passed`, `feedback` |

### Polling Loop (`main.py`)

```
while True:
    workflow_id = generate_id()
    email = fetch_pending_email()  # FOR UPDATE SKIP LOCKED
    if email:
        state = build_initial_state(email)
        graph.invoke(state, config={"configurable": {"thread_id": email_id}})
    else:
        sleep(POLL_INTERVAL)
```

**Concurrency safety:** `fetch_pending_email()` uses `SELECT ... FOR UPDATE SKIP LOCKED`, allowing multiple workers to claim different emails safely.

### Graph Construction

Built once at startup via `build_graph()` in `graph.py`. Compiled with `InMemorySaver`.

The graph also has a `__main__` block that exports a Mermaid PNG to `workflow_graph.png`.

---

## 7. Workflow Nodes

### 7.1 Email Loading & Reply Handling

| Node | Reads | Writes | Router |
|------|-------|--------|--------|
| `load_incoming_email` | `email_id` | All state fields from DB | — |
| `check_reply` | `reply_to` | — | `new_request` / `reply` |
| `resolve_parent_email` | `reply_to` | `parent_resolved`, `parent_email_id` | — |
| `load_parent_request` | `reply_to`, optional fields | Inherited fields from parent | — |
| `check_reply_limit` | `replies_count` | `replies_count` (incremented) | `ok` / `exceeded` |

### 7.2 Whitelist & Authorization

| Node | Reads | Writes | Router |
|------|-------|--------|--------|
| `verify_whitelist` | `requester_email` | `whitelisted`, `region` | `authorized` / `not_authorized` |
| `persist_whitelist_status` | `whitelisted`, `region` | (DB write) | — |

### 7.3 Extraction & Validation

| Node | Reads | Writes | Router |
|------|-------|--------|--------|
| `extract_request_data` | `subject`, `body`, extractable fields | Missing extractable fields | `success` / `failure` |
| `validate_request` | All extractable fields | `validation_passed`, `feedback` | — |
| `persist_validation_results` | All extracted + validation fields | (DB write), `status` | `vpn`/`otp`/`pwd`/`unlock`/`feedback`/`escalate` |

### 7.4 Action Handlers

| Node | API Call | Required State Fields |
|------|----------|----------------------|
| `vpn_handler` | `snoc_client.create_vpn()` | `pos_code`, `pos_name`, `region`, `otp_number`(phone), `requester_email` |
| `otp_handler` | `snoc_client.update_otp()` | `pos_code`, `otp_number` |
| `password_reset_handler` | `snoc_client.reset_password()` | `pos_code`, `requester_email` |
| `account_unlock_handler` | `snoc_client.unlock_account()` | `pos_code`, `region` |

### 7.5 Terminal Nodes

| Node | Writes | Behavior |
|------|--------|----------|
| `send_feedback_email` | (SMTP send) | Returns `awaiting_reply` status on success |
| `send_reply_email` | (SMTP send) | Returns `completed`/`failed` based on status |
| `send_notification_email` | (SMTP send) | Notifies all supervisors (`data/supervisors.csv`) after an escalation; runs between `escalate_request` and `send_reply_email` |
| `escalate_request` | `status = escalated` | Calls `snoc_client.create_escalation()`; always returns `escalated` even if the SNOC call fails |
| `persist_final_status` | (DB write) | Terminal node, returns `{}` |

**Reply limit:** `check_reply_limit` uses `_REPLY_LIMIT = 3` — the 3rd reply escalates (at most 2 reply cycles are accepted). This matches `architecture.md` ("less than 3").

---

## 8. Workflow Tools

### 8.1 `ad_service.py` — Mock Active Directory

| Attribute | Value |
|-----------|-------|
| Type | CSV file reader |
| Data source | `data/ad_whitelist.csv` |
| Returns | `dict` with `whitelisted` (bool) and `region` (str or None) |
| Error handling | Returns not-whitelisted if file missing, email empty, or email not found |

### 8.2 `snoc_service.py` — SNOC REST Client

| Attribute | Value |
|-----------|-------|
| Base URL | `SNOC_BASE_URL` env var (default: `http://localhost:13099`) |
| Auth | Bearer token via `SNOC_API_KEY` (header is only sent when a key is configured) |
| Timeout | 30s |
| Endpoints | `/api/accounts/vpn/`, `/otp/`, `/password/`, `/unlock/`, `/escalate/` |
| Error handling | Returns `{success: bool, message: str}` never raises |

### 8.3 `gmail_service.py` — SMTP Email Sender

| Attribute | Value |
|-----------|-------|
| Server | `SMTP_HOST` (default: `smtp.gmail.com:587`) |
| Security | STARTTLS |
| Auth | `SMTP_USERNAME` + `SMTP_PASSWORD` (falls back to `GMAIL_EMAIL` + `GMAIL_APP_PASSWORD`) |
| Returns | `{success: bool, message: str}` |

### 8.4 `extraction_llm.py` — Dual-Provider LLM Extraction

| Attribute | Value |
|-----------|-------|
| Model (Gemini) | `gemma-4-26b-a4b-it` |
| Provider (default) | Google Gemini API (`GEMINI_API_KEY`) |
| Provider (local) | Any OpenAI-compatible endpoint when `USE_LOCAL_LLM=true` → `LOCAL_LLM_URL` (default `http://localhost:8003/v1`), `LOCAL_LLM_MODEL` (default `google/gemma-4-12B-it`), `LOCAL_LLM_API_KEY` |
| Rate limit | 15 requests/minute (fixed-window limiter, Gemini only) |
| Retry | 3 attempts, exponential backoff (1s, 2s, 4s) |
| Output | Structured JSON via Pydantic schema |
| Language | French + Algerian Darija prompts |
| Error behavior | Raises `RuntimeError` after retry exhaustion (an empty LLM response returns `{}` without retry) |

> **Djezzy note:** switching to the Djezzy-hosted LLM is configuration-only: `USE_LOCAL_LLM=true`, point `LOCAL_LLM_URL` at the Djezzy AI server.

### 8.5 Chat Assistant (`workflow/chat/`)

A separate LangGraph ReAct-style loop (`call_llm → execute_tools → call_llm → … → end`) that powers the frontend chatbot:

| File | Responsibility |
|------|----------------|
| `chat_graph.py` | Builds the chat `StateGraph` (lazy singleton) |
| `chat_nodes.py` | `call_llm` (local endpoint probe → Gemini → keyword fallback), `execute_tools_node`, `should_continue` router, Arabic detection |
| `chat_service.py` | SSE streaming for the chat endpoint, token chunking, message persistence |
| `chat_tools.py` | Gemini function-calling declarations + `execute_tool` dispatcher (account stats, KPIs, recent operations, operations by type, account lookup, escalations, system time) |
| `chat_state.py` | `ChatState` TypedDict with accumulated `history` |
| `database.py` / `models.py` | SQLAlchemy engine (SQLite fallback) + ORM models incl. `ChatConversation`/`ChatMessage` |
| `proactive_engine.py` | Periodic analysis every 300s (anomalous animator activity >10 ops/h, AI success rate <80%, pending escalations >5, locked accounts); broadcasts alerts via in-process asyncio queues; generates the welcome summary |
| `snoc_service.py` | Read-only KPI / account / operation queries shared with the chat tools |

---

## 9. SNOC Backend API

### Routers (14)

| Router | Prefix | Responsibility |
|--------|--------|----------------|
| `auth` | `/api/auth` | JWT login (`bcrypt` password check), `/me`, seeds default users |
| `accounts` | `/api/accounts` | List/create/get/lock/unlock POS accounts |
| `vpn` | `/api/accounts/vpn/` | Create VPN account (AD account creation) |
| `otp` | `/api/accounts/otp/` | Update OTP phone number |
| `password` | `/api/accounts/password/` | Reset password |
| `unlock` | `/api/accounts/unlock/` | Unlock account |
| `escalate` | `/api/accounts/escalate/` | Create/list/assign/resolve escalations |
| `operations` | `/api/operations` | Recent operations, by-type counts, per-account history, audit feed |
| `dashboard` | `/api/dashboard` | KPIs, workflow health/timeline, trends, notifications, system status |
| `emails` | `/api/emails` | List ingested emails (newest first) |
| `analytics` | `/api/analytics` | Raw-SQL analytics (KPIs, regions, escalations, hourly volume, top POS) |
| `logs` | `/api/logs` | JSONL log reading with filters, pagination, export, clear |
| `settings` | `/api/settings` | Profile / email config / preferences / security (in-memory) |
| `chat` | `/api/chat` | SSE chat stream, welcome summary, live event stream |

**Auth:** a global `AuthMiddleware` guards all routes except `/`, `/health`, `/docs`, `/openapi.json`, `/api` (see Known Issues: the `"/"` exemption currently matches every path, so JWT is effectively not enforced). Default seeded users: `admin@snoc.dz` / `admin123` (admin) and `animateur@snoc.dz` / `anim123` (animateur).

### Endpoints (core mock business API)

| Method | Path | Description |
|--------|------|-------------|
| GET | `/` | Root info → `/docs` |
| GET | `/health` | Health check |
| GET | `/api/accounts/` | List all accounts |
| POST | `/api/accounts/` | Create account |
| GET | `/api/accounts/{pos_code}` | Get account by POS code |
| POST | `/api/accounts/vpn/` | Create VPN account |
| POST | `/api/accounts/otp/` | Update OTP phone number |
| POST | `/api/accounts/password/` | Reset password |
| POST | `/api/accounts/unlock/` | Unlock account |
| POST | `/api/accounts/escalate/` | Create escalation alert |

### Models

**`SNOCAccount`** (`snoc_accounts`):

| Column | Type | Constraints |
|--------|------|-------------|
| id | UUID | PK, default uuid4 |
| pos_code | String(8) | UNIQUE, NOT NULL, indexed |
| pos_name | String(255) | NOT NULL |
| region | String(100) | NOT NULL |
| phone | String(20) | NULLABLE |
| email | String(255) | NULLABLE |
| password_hash | String(255) | NULLABLE |
| status | String(20) | DEFAULT 'active' |
| created_at | DateTime(tz=True) | DEFAULT utcnow |
| updated_at | DateTime(tz=True) | ON UPDATE utcnow |

**`SNOCOperation`** (`snoc_operations`):

| Column | Type | Constraints |
|--------|------|-------------|
| id | UUID | PK, default uuid4 |
| account_id | UUID | FK → snoc_accounts.id, NULLABLE |
| operation_type | String(50) | NOT NULL |
| details | JSONB | NULLABLE |
| performed_by | String(255) | NULLABLE |
| status | String(20) | NOT NULL |
| created_at | DateTime(tz=True) | DEFAULT utcnow |

**`User`** (auth):

| Column | Type | Constraints |
|--------|------|-------------|
| id | Integer | PK |
| email | String(255) | UNIQUE, NOT NULL |
| password_hash | String(255) | bcrypt |
| name | String(255) | |
| role | String(50) | `admin` / `animateur` |

Additional models exist for the dashboard (SNOCEmail, ChatConversation, ChatMessage). The backend uses SQLAlchemy with a SQLite fallback (`snoc_local.db`) when `DATABASE_URL` is not set.

### Default Password Generation

Format: `Snoc{pos_code}@{8_random_hex_chars}`
Hashing: SHA-256 (note: should be upgraded to bcrypt/argon2 for production)

---

## 10. Frontend Dashboard

### Tech Stack

| Technology | Version | Purpose |
|------------|---------|---------|
| React | 19 | UI framework |
| TypeScript | 5.x (pinned ~6.0.2) | Type safety |
| Vite | 6 | Build tool |
| Tailwind CSS | 4 | Styling |
| Recharts | 3.9 | Charts |
| Axios | 1.18 | HTTP client |
| jsPDF | 4.2 | PDF report generation |
| Lucide React | 1.25 | Icons |
| Oxlint | 1.71 | Linting |

### Pages

All pages are implemented (React Router, `BrowserRouter`):

| Route | Component |
|-------|-----------|
| `/login` | `LoginPage` (mock auth: auto-login as admin, role gating) |
| `/dashboard` | `DashboardPage` + 6 card components |
| `/email` | `EmailRequestsPage` (inbox, filters, CSV export) |
| `/pos` | `POSAccountsPage` + 8 sub-components |
| `/escalations` | `EscalationsPage` (assign/resolve, optimistic updates) |
| `/execute` | `ExecuteOperationsPage` (manual unlock/password/OTP/VPN/lock) |
| `/analytics` | `AnalyticsPage` (charts, PDF/CSV export) |
| `/workflow` | `WorkFlowMonitor` + `LivePipelineBoard` (pipeline visualization) |
| `/chatbot` | `ChatPage` + `ChatPanel` (SSE chat with proactive alerts) |
| `/snoc-logs` | `SnocLogsPage` (audit trail) |
| `/logs` | `SystemLogsPage` (live SSE log stream) |
| `/settings` | `SettingsPage` (profile, preferences, security) |

### Routing & Auth

- **React Router** (`BrowserRouter`), not state-based navigation. Route `/*` is wrapped in a `ProtectedRoute`; role filtering limits `animateur` to `/execute` only.
- JWT stored in `localStorage` (`snoc_token`); the axios client attaches it in a request interceptor and clears it on 401.
- Contexts: `AuthContext`, `ThemeContext` (dark/light persisted), `AutoRefreshContext` (15s polling toggle), `ChatContext` (SSE stream + unread counter).

### State of Data

- The dashboard previously used hardcoded mock data; the current pages call the backend APIs (`/api/dashboard`, `/api/analytics`, etc.). Mock datasets remain in `src/data/` for offline development. The legacy `Dashboard.tsx` (real-API) is unused.

### Docker Deployment

Multi-stage build:
1. **Stage 1** (node:20-slim): `npm install` + `npm run build` (with `VITE_API_URL` build arg)
2. **Stage 2** (nginx:alpine): Serves `dist/` on port 80

`nginx.conf` proxies `/api/` → `snoc-backend:8080` and `/logs/` → `snoc-agent:8000`, with SPA fallback to `index.html`.

---

## 11. Database Schema

### `emails` (Supabase/PostgreSQL)

```sql
CREATE TABLE emails (
    email_id UUID PRIMARY KEY,
    requester_email VARCHAR(255) NOT NULL,
    subject TEXT NOT NULL,
    body TEXT NOT NULL,
    raw_email JSONB,
    timestamp TIMESTAMPTZ DEFAULT NOW(),
    status VARCHAR(20) DEFAULT 'received',
    reply_to UUID REFERENCES emails(email_id),
    replies_count INTEGER DEFAULT 0,
    region VARCHAR(100),
    whitelisted BOOLEAN DEFAULT FALSE,
    request_type VARCHAR(50),
    pos_code VARCHAR(8),
    pos_name VARCHAR(255),
    otp_number VARCHAR(20),
    error_message TEXT,
    feedback TEXT
);
```

### `snoc_accounts` (managed by backend)

```sql
CREATE TABLE snoc_accounts (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    pos_code VARCHAR(8) UNIQUE NOT NULL,
    pos_name VARCHAR(255) NOT NULL,
    region VARCHAR(100) NOT NULL,
    phone VARCHAR(20),
    email VARCHAR(255),
    password_hash VARCHAR(255),
    status VARCHAR(20) DEFAULT 'active',
    created_at TIMESTAMPTZ DEFAULT NOW(),
    updated_at TIMESTAMPTZ DEFAULT NOW()
);
```

### `snoc_operations` (audit log)

```sql
CREATE TABLE snoc_operations (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    account_id UUID REFERENCES snoc_accounts(id),
    operation_type VARCHAR(50) NOT NULL,
    details JSONB,
    performed_by VARCHAR(255),
    status VARCHAR(20) NOT NULL,
    created_at TIMESTAMPTZ DEFAULT NOW()
);
```

### Additional tables (backend SQLAlchemy)

- `users` — dashboard auth (email, bcrypt `password_hash`, name, role `admin`/`animateur`)
- `snoc_emails` — ingested emails for the dashboard email list
- `chat_conversations` / `chat_messages` — chat assistant history

> **Note:** the backend/chat layer uses SQLAlchemy with a SQLite fallback (`snoc_local.db`) when `DATABASE_URL` is unset; the workflow layer always requires PostgreSQL (`psycopg2`).

---

## 12. Testing Strategy

### Test Framework

- **Framework:** pytest
- **Config:** `tests/pytest.ini`
- **Custom markers:** `slow` (real API calls), `integration` (multi-component)
- **Total tests:** 400+

### Test Organization

| Directory | Files | Coverage |
|-----------|-------|----------|
| `tests/test_infrastructure/` | 3 | State, graph structure, main loop |
| `tests/test_backend/` | 7 | All 6 routers, service layer |
| `tests/test_nodes/` | 17 | All 17 workflow nodes |
| `tests/test_tools/` | 4 | AD, SNOC, Gmail, Extraction LLM |
| `tests/fixtures/` | 2 | Sample email test data |

### Mocking Strategy

| Layer | Technique |
|-------|-----------|
| Database (workflow) | `autouse` fixture patches `get_connection` globally |
| Database (backend) | In-memory SQLite with JSONB → JSON patch |
| External APIs | `unittest.mock.patch` on import in module under test |
| Logging | Patch `log_event` and `logger` |

### Key Patterns

- **Contract testing**: Every function returns dict with expected keys
- **Logging schema validation**: Every node assert logs contain `{timestamp, workflow_id, email_id, node, action, status, duration_ms, message, details}`
- **Edge case coverage**: None values, empty strings, whitespace-only, special characters, non-standard statuses

### Gaps

- No unit tests for `extract_fields` (only integration tests with real Gemini API)
- No end-to-end graph integration tests
- No direct unit tests for DB query functions
- No concurrency tests for reply-limit counter

---

## 13. Environment Variables

### Required

| Variable | Purpose | Notes |
|----------|---------|-------|
| `DATABASE_URL` | PostgreSQL connection string | Currently Supabase; future: Djezzy-hosted PostgreSQL |
| `GMAIL_EMAIL` | Inbox address to monitor | Djezzy: Djezzy mailbox |
| `GMAIL_APP_PASSWORD` | App password for IMAP/SMTP | Djezzy: Djezzy mailbox credentials |

### LLM (Current — Gemini)

| Variable | Purpose |
|----------|---------|
| `GEMINI_API_KEY` | Google Gemini API key for LLM extraction (required only when `USE_LOCAL_LLM` is false) |

### LLM (Local / Djezzy AI servers)

| Variable | Default | Purpose |
|----------|---------|---------|
| `USE_LOCAL_LLM` | `false` | Set `true` to use a local OpenAI-compatible endpoint instead of Gemini |
| `LOCAL_LLM_URL` | `http://localhost:8003/v1` | Base URL of the LLM endpoint (Djezzy: Djezzy AI server) |
| `LOCAL_LLM_MODEL` | `google/gemma-4-12B-it` | Model name (extraction default: `gemma-4-26b-a4b-it` on Gemini) |
| `LOCAL_LLM_API_KEY` | dev key in `settings.py` | API key for the local LLM server (Djezzy: Djezzy key, never commit) |

### Backend / Integration

| Variable | Default | Purpose |
|----------|---------|---------|
| `SNOC_BASE_URL` | `http://localhost:13099` | URL of SNOC backend (mock; Djezzy: real SNOC) |
| `SNOC_API_KEY` | — | Bearer key for SNOC calls (present in `.env.example`) |
| `TEAM_VERSIONS` | — | Comma-separated team list (documented in README) |
| `JWT_SECRET` / `JWT_ALGORITHM` / `JWT_EXPIRY_HOURS` | dev defaults in `backend/config.py` | Dashboard auth tokens |

### Optional

| Variable | Default | Purpose |
|----------|---------|---------|
| `POLL_INTERVAL` | `120` (workflow) / `30` (ingestion, `.env.example` uses `10`) | Seconds between polls |
| `VERSION` | `nacer` | Team identifier for query scoping |
| `LOG_LEVEL` | `INFO` | Logging verbosity |
| `SMTP_HOST` | `smtp.gmail.com` | SMTP server (Djezzy: Djezzy mail server) |
| `SMTP_PORT` | `587` | SMTP port (STARTTLS) |
| `SMTP_USERNAME` | falls back to `GMAIL_EMAIL` | SMTP login |
| `SMTP_PASSWORD` | falls back to `GMAIL_APP_PASSWORD` | SMTP password |
| `MAIL_FROM` | falls back to `noreply@snoc.dz` | From-address |
| `IMAP_SERVER` / `IMAP_PORT` | `imap.gmail.com:993` | Ingestion mailbox (Djezzy: Djezzy mail server) |
| `VITE_API_URL` / `VITE_API_KEY` | `''` | Frontend build-time API base URL and key |

> **Security note:** `.env.example` currently contains real-looking credentials (Gmail app password, Supabase DSN, Gemini key). These must be rotated and removed before the Djezzy delivery.

---

## 14. Security Considerations

### Current Issues

| Issue | Severity | Location |
|-------|----------|----------|
| `.env.example` contains live-looking secrets (Gmail app password, Supabase DSN, Gemini key) | **Critical** | `.env.example`, `workflow/config/settings.py` (hardcoded `LOCAL_LLM_API_KEY` default) |
| SHA-256 password hashing for SNOC account passwords (should be bcrypt/argon2) | **Critical** | `snoc_platform/backend/services/snoc_service.py` |
| Auth middleware is effectively bypassed (`AUTH_EXEMPT` contains `"/"`, and matching uses `startswith`, so every path is exempt) | **High** | `snoc_platform/backend/middleware.py` |
| Password hash exposed in API responses | **High** | `AccountResponse` schema includes `password_hash` |
| Plaintext password returned in API responses | **High** | VPN and password reset endpoints |
| Password hash logged in operation details | **High** | `snoc_service.py` logs old/new hashes |
| Default seeded admin credentials (`admin@snoc.dz`/`admin123`) | **High** | `routers/auth.py` |
| CORS allows all origins with credentials | **Medium** | `allow_origins=["*"]` with `allow_credentials=True` |
| Container runs as root | **Medium** | No `USER` directive in any Dockerfile |
| `otp_number` stored in `phone` column | **Medium** | Semantic mismatch in data model |

### Recommended Fixes (Djezzy production)

1. Rotate and remove all secrets from `.env.example` and source defaults
2. Replace SHA-256 with bcrypt or argon2 via `passlib`
3. Remove `password_hash` from API response schemas
4. Never return plaintext passwords in API responses
5. Fix or remove `AuthMiddleware`; enforce JWT on all routes except health/docs
6. Restrict CORS origins in production
7. Add `USER appuser` to all Dockerfiles
8. Wire authentication to Djezzy Active Directory SSO

---

## 15. Known Issues & Discrepancies

| Issue | Detail | Source |
|-------|--------|--------|
| `SNOC_API_KEY` / `SNOC_BASE_URL` / `TEAM_VERSIONS` | Now present in `.env.example` (`SNOC_BASE_URL=http://localhost:13099/`); `TEAM_VERSIONS` only documented in README | Config audit |
| `VERSION` (singular) vs `TEAM_VERSIONS` (plural) | `.env.example`/settings use `VERSION`; README documents `TEAM_VERSIONS` | Potential confusion |
| `send_notification_email` node undocumented in older docs | Exists in the graph (19 custom nodes total) and notifies supervisors on escalation | Now documented in §7.5 |
| Reply limit mismatch | `README.md` says "max 5 replies"; code uses `_REPLY_LIMIT = 3` (3rd reply escalates). `architecture.md` says `< 3` (matches code) | Logic vs doc gap |
| `architecture.md` said "not yet fully implemented" | All 19 nodes, 4 tools, backend, frontend and chat are implemented | Stale doc (fixed) |
| `bool("false")` evaluates to `True` | Documented in tests — whitelist CSV `False` is truthy | Known bug |
| `int(None)` crashes | Documented in tests — missing `replies_count` in some paths | Edge case |
| Auth middleware bypass | `AUTH_EXEMPT` contains `"/"` and matching is `startswith` → all paths exempt | Known issue |
| `proactive_engine.py` duplicated | `backend/services/` copy is unused; the app imports `workflow.chat.proactive_engine` | Code duplication |
| Frontend `.env` | `snoc_platform/frontend/.env` holds `VITE_API_URL` build config | Deployment config |
| No database in docker-compose | Local dev requires external PostgreSQL (Supabase currently); backend/chat fall back to SQLite | Dev experience |
| Railway config still present | `railway.json` exists but services now run via docker-compose; `.env.example` still references a Railway URL | Infrastructure change |
| Djezzy migrations pending | DB, AD, email, LLM and SNOC need to be migrated to Djezzy infrastructure | Upcoming work |
| No CI/CD pipeline | No GitHub Actions or deployment automation | Ops gap |
| No database migration tooling | No Alembic; schema managed via `create_all()` at import time | Schema management |

---

## 16. Future Improvements

| Priority | Improvement | Rationale |
|----------|-------------|-----------|
| **Immediate (Djezzy)** | Migrate DB to Djezzy-hosted PostgreSQL | Replace Supabase dependency |
| **Immediate (Djezzy)** | Point LLM at Djezzy AI servers (`USE_LOCAL_LLM=true`) | Replace Gemini API dependency |
| **High (Djezzy)** | Real Active Directory integration (LDAP/Graph) | Replace CSV mock with Djezzy AD |
| **High (Djezzy)** | Real SNOC API integration | Replace mock backend with Djezzy platform |
| **High (Djezzy)** | Djezzy email platform integration | Replace Gmail demo box |
| **High** | Database migrations (Alembic) | Safe schema evolution |
| **High** | CI/CD pipeline | Automated testing + deployment |
| **High** | Monitoring & alerting (Sentry, Prometheus) | Production observability |
| **High** | Fix auth enforcement (AuthMiddleware bypass, SSO with Djezzy AD) | Production security |
| **Medium** | PostgreSQL in docker-compose | Offline local development |
| **Medium** | PostgreSQL Saver (LangGraph) | Crash recovery, time-travel debugging |
| **Medium** | Connection pooling (db) | Better concurrency |
| **Medium** | Retry logic for SMTP & SNOC calls | Transient failure resilience |
| **Medium** | Health check endpoint on workflow worker | Container orchestration |
| **Medium** | Rate limiting on API endpoints | Production hardening |
| **Low** | Confidence scores for LLM extraction | Extraction quality metrics |
| **Low** | Real-time WebSocket notifications | Frontend UX improvement |
| **Low** | Workflow replay & audit dashboard | Operational visibility |
| **Low** | OpenTelemetry tracing | Distributed system debugging |
| **Low** | HTML email templates | Richer user communication |
| **Low** | i18n for validation messages | Multi-language support |

---

## Appendix A: Directory Layout

```
C:\S-NOC complaints segmentaion\
├── .opencode/                    # OpenCode agent framework
│   ├── agents/                   # Agent definitions
│   └── skills/                   # Skill definitions
├── ingestion/                    # Email Ingestion Service
│   ├── __init__.py
│   ├── api.py                    # FastAPI REST API
│   ├── config.py                 # Environment configuration
│   ├── db.py                     # PostgreSQL operations
│   ├── email_reader.py           # IMAP email parsing
│   ├── listener.py               # Polling loop
│   ├── main.py                   # Entry point
│   ├── Dockerfile                # Container build
│   └── requirements.txt          # Dependencies
├── workflow/                     # LangGraph Workflow
│   ├── __init__.py
│   ├── graph.py                  # StateGraph construction
│   ├── main.py                   # Worker loop
│   ├── state.py                  # WorkflowState TypedDict
│   ├── config/
│   │   ├── __init__.py
│   │   └── settings.py           # Configuration
│   ├── db/
│   │   ├── __init__.py
│   │   ├── connection.py         # psycopg2 singleton
│   │   └── queries.py            # SQL queries
│   ├── logging/
│   │   ├── __init__.py
│   │   └── logger.py             # JSONL + console logging
│   ├── nodes/                    # 19 node files
│   │   ├── __init__.py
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
│   ├── tools/                    # 4 tool files (integration boundary with Djezzy)
│   │   ├── __init__.py
│   │   ├── ad_service.py
│   │   ├── snoc_service.py
│   │   ├── gmail_service.py
│   │   └── extraction_llm.py
│   └── chat/                     # Chat assistant subsystem
│       ├── __init__.py
│       ├── chat_graph.py
│       ├── chat_nodes.py
│       ├── chat_service.py
│       ├── chat_state.py
│       ├── chat_tools.py
│       ├── database.py
│       ├── models.py
│       ├── proactive_engine.py
│       └── snoc_service.py
├── snoc_platform/
│   ├── backend/                  # Mock SNOC API + dashboard/auth API
│   │   ├── main.py
│   │   ├── config.py
│   │   ├── database.py
│   │   ├── models.py
│   │   ├── schemas.py
│   │   ├── middleware.py
│   │   ├── Dockerfile
│   │   ├── requirements.txt
│   │   ├── .dockerignore
│   │   ├── routers/
│   │   │   ├── __init__.py
│   │   │   ├── accounts.py
│   │   │   ├── vpn.py
│   │   │   ├── otp.py
│   │   │   ├── password.py
│   │   │   ├── unlock.py
│   │   │   ├── escalate.py
│   │   │   ├── operations.py
│   │   │   ├── dashboard.py
│   │   │   ├── emails.py
│   │   │   ├── analytics.py
│   │   │   ├── logs.py
│   │   │   ├── settings.py
│   │   │   ├── auth.py
│   │   │   └── chat.py
│   │   └── services/
│   │       ├── __init__.py
│   │       └── snoc_service.py
│   └── frontend/                 # React Dashboard (React Router, auth, chat)
│       ├── Dockerfile
│       ├── nginx.conf
│       ├── package.json
│       ├── vite.config.ts
│       └── src/
│           ├── main.tsx
│           ├── App.tsx
│           ├── api/              # API client modules (18 files)
│           ├── components/       # UI components (33 files)
│           ├── context/          # Auth / Theme / AutoRefresh / Chat
│           ├── types/            # TypeScript types
│           ├── utils/            # PDF/CSV generation
│           └── data/             # Mock data
├── tests/                        # Pytest suite
│   ├── conftest.py
│   ├── pytest.ini
│   ├── fixtures/
│   ├── test_backend/
│   ├── test_infrastructure/
│   ├── test_nodes/
│   └── test_tools/
├── data/
│   └── ad_whitelist.csv          # Mock AD whitelist
├── docs/
│   ├── data/                     # CSV datasets
│   ├── notebooks/                # Jupyter notebooks
│   └── MVP-grill.md              # MVP definition
├── logs/                         # Runtime logs
├── .env                          # Production secrets
├── .env.example                  # Template
├── .dockerignore
├── docker-compose.yml            # Local orchestration
├── Dockerfile                    # Root (ingestion + workflow)
├── requirements.txt              # Workflow deps
├── supervisord.conf              # Process manager config
├── architecture.md               # Architecture spec (1090 lines)
├── AGENTS.md                     # OpenCode agent defs
├── PROBLEM-DEFINITION.md         # Business problem
├── README.md                     # Quickstart
└── DOCUMENTATION.md              # This file
```
