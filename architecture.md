# architecture.md

# AI-Powered Email Complaint Automation System

## Project Overview

This project is an AI-driven workflow that automates the processing of customer support requests received through Gmail.

The system continuously monitors a Gmail inbox, ingests newly received emails, extracts structured information using an LLM, validates the extracted data using deterministic business rules, executes the requested action through internal APIs, and escalates exceptional cases to a supervisor dashboard.

The workflow is orchestrated using **LangGraph**, while every important operation is persisted to a database and logged in a structured JSON format.

This repository contains the **fully implemented** system (email ingestion, 19-node LangGraph workflow, 4 external tools, mock SNOC backend, dashboard frontend, and chat assistant). Every implementation decision must continue to follow this document.

The system is currently delivered against mock infrastructure (CSV Active Directory, mock SNOC backend, Gmail, Supabase PostgreSQL, Gemini LLM). **Delivery target: Djezzy**, which operates its own real infrastructure — see the [Djezzy Integration](#gz-integration) section for the exact mapping and for what needs to change at integration time.

---

# Design Principles

The system follows several core principles.

## Database is the Source of Truth

LangGraph state is temporary.

Every important update must be persisted back to the database.

The database always contains the latest known state of every request.

---

## LangGraph State is the Working Memory

The LangGraph state represents the current request being processed.

Nodes should read from the state, update the state, and whenever appropriate, synchronize changes back into the database.

---

## Every Node Has One Responsibility

Each node should perform exactly one task.

Examples:

* Load Incoming Email
* Verify Whitelist
* Extract Request Data
* Validate Request
* Send Feedback Email
* Escalate Request
* Persist Final Status

Nodes should remain independent and modular.

---

## AI Performs Extraction Only

The LLM is responsible only for understanding natural language.

Business rules are never delegated to the LLM.

Validation is deterministic.

Routing is deterministic.

API execution is deterministic.

---

# Djezzy Integration

The solution is delivered to **Djezzy**. Djezzy already operates the real infrastructure that this system currently mocks. The workflow logic (graph, nodes, state, validation rules) **does not change** when integrating with Djezzy; only the **external tool layer** and **configuration** are swapped.

## Integration Map

| Current Component (Mock) | Djezzy Real Component | Change Required at Integration |
|--------------------------|-------------------|--------------------------------|
| `workflow/tools/ad_service.py` (CSV whitelist) | **Djezzy Active Directory** | Replace the CSV lookup with a real AD client (LDAP/LDAPS or Graph API): verify the sender, retrieve region/group metadata. The node contract (`{"whitelisted": bool, "region": str}`) stays identical. |
| `workflow/tools/gmail_service.py` + `ingestion/email_reader.py` (Gmail IMAP/SMTP) | **Djezzy corporate email platform** | Point the IMAP poller and SMTP sender at the Djezzy mail platform (server, port, credentials via env vars `IMAP_SERVER`, `SMTP_HOST`, etc.). Keep the same message flow: poll → store → trigger workflow → send replies. |
| `workflow/tools/snoc_service.py` + `snoc_platform/backend` (mock REST API) | **Djezzy real SNOC platform** | Replace the mock REST client with the real SNOC API client (endpoints, auth, payloads from the SNOC team). The 5 call contracts (`create_vpn`, `update_otp`, `reset_password`, `unlock_account`, `create_escalation`) remain the integration boundary. The mock backend is retired or kept as a dev sandbox. |
| `workflow/tools/extraction_llm.py` (Gemini or local) | **Djezzy AI servers (self-hosted LLM)** | Already supported: set `USE_LOCAL_LLM=true` and point `LOCAL_LLM_URL` at the Djezzy-hosted OpenAI-compatible endpoint (`LOCAL_LLM_MODEL` selects the model). No code change needed in the extraction tool. The chat assistant (`workflow/chat/`) follows the same provider selection. |
| `DATABASE_URL` (Supabase PostgreSQL) | **Djezzy-hosted PostgreSQL** | Change the connection string. Schema is created via SQLAlchemy/`create_all` and SQL DDL in `docs`; Djezzy DBA should own migrations for production. |
| Dashboard / backend | **Djezzy network & SSO** | Frontend and backend are deployed on Djezzy servers; JWT auth exists in the backend and should be wired to Djezzy Active Directory SSO for production. |

## What Changes in the LangGraph Tools

The user-facing integration point is the **`workflow/tools/` layer** (plus `ingestion/email_reader.py` and `ingestion/listener.py` for the mailbox):

1. `ad_service.py` — replace CSV mock with Djezzy AD client (same return contract).
2. `gmail_service.py` — configure the Djezzy mail platform (or replace with the Djezzy SMTP/Exchange connector).
3. `snoc_service.py` — replace mock endpoints with real SNOC APIs; map payloads to the SNOC field names.
4. `extraction_llm.py` — flip `USE_LOCAL_LLM=true` + Djezzy endpoint (no code change).
5. `ingestion/email_reader.py` — connect to the Djezzy mailbox via IMAP (or the Djezzy mail API).

Nothing inside `workflow/nodes/`, `workflow/graph.py`, or the validation rules needs to change: they already talk only to the tool layer and the database.

## Environment Changes

All Djezzy-specific values live in environment variables (see `workflow/config/settings.py`, `ingestion/config.py`, `snoc_platform/backend/config.py`):

| Variable | Current | Djezzy Value |
|----------|---------|----------|
| `GMAIL_EMAIL` / `GMAIL_APP_PASSWORD` | Gmail demo box | Djezzy mailbox + credentials |
| `IMAP_SERVER` / `IMAP_PORT` | `imap.gmail.com:993` | Djezzy mail server |
| `SMTP_HOST` / `SMTP_PORT` | `smtp.gmail.com:587` | Djezzy mail server |
| `DATABASE_URL` | Supabase pooler | Djezzy PostgreSQL DSN |
| `SNOC_BASE_URL` / `SNOC_API_KEY` | `http://localhost:13099` mock | Real SNOC API base URL + key |
| `USE_LOCAL_LLM` | `false` | `true` |
| `LOCAL_LLM_URL` / `LOCAL_LLM_MODEL` / `LOCAL_LLM_API_KEY` | localhost / gemma | Djezzy AI server endpoint + model + key |
| `TEAM_VERSIONS` | dev team list | Djezzy team list |

## Governance & Security at Djezzy

- Real AD means the whitelist is no longer a CSV: authorization decisions come from Djezzy directories in real time.
- Production deployments must follow Djezzy security policy: no plaintext secrets in `.env.example`, bcrypt/argon2 password hashing, restricted CORS, non-root containers, TLS everywhere.
- The audit trail (structured logs + `snoc_operations`) must be retained per Djezzy governance rules.

---

# Ground Truth — Nodes & Tools

## LangGraph Nodes

| # | Node Name | Description |
|---|-----------|-------------|
| 1 | **Start** | Default LangGraph entry node. Begins the workflow after being triggered by the Workflow Trigger. |
| 2 | **Load Incoming Email** | Reads the newly ingested email from the Workflow Database and initializes the LangGraph state with its contents. |
| 3 | **Verify Whitelist** | Uses the Active Directory Service to verify whether the sender is authorized and retrieves metadata such as the sender's region. |
| 4 | **Persist Whitelist Status** | Writes the whitelist verification results to the Workflow Database, including the `whitelisted` and `region` fields. |
| 5 | **Check Reply** | Determines whether the current email is a new request or a reply to a previous conversation. |
| 6 | **Resolve Parent Email** | Identifies the original email referenced by the reply using the `reply_to` relationship. |
| 7 | **Load Parent Request** | Reads the original request from the Workflow Database and initializes the workflow state with the previously stored request data. |
| 8 | **Check Reply Limit** | Verifies that the number of replies received for the request is below the allowed threshold (3rd reply escalates). |
| 9 | **Extract Request Data** | Uses the Information Extraction LLM to populate only the missing fields in the workflow state from the current email. Existing fields must never be overwritten. |
| 10 | **Validate Request** | Applies deterministic data quality and business validation rules to the extracted information. |
| 11 | **Persist Validation Results** | Stores validated fields and any validation feedback in the Workflow Database. |
| 12 | **Send Feedback Email** | Uses the Gmail Service to send a response requesting any missing or invalid information from the requester. |
| 13 | **VPN Handler** | Executes VPN-related operations through the SNOC Service APIs. |
| 14 | **OTP Handler** | Executes OTP-related operations through the SNOC Service APIs. |
| 15 | **Password Reset Handler** | Executes password reset operations through the SNOC Service APIs. |
| 16 | **Account Unlock Handler** | Executes account unlock operations through the SNOC Service APIs. |
| 17 | **Escalate Request** | Creates an escalation in the SNOC Service whenever the workflow cannot continue automatically. |
| 18 | **Send Notification Email** | Notifies the supervisors (from `data/supervisors.csv`) by email whenever a request is escalated. Runs between escalation and the terminal reply. |
| 19 | **Persist Final Status** | Writes the final workflow status (such as `completed`, `failed`, `escalated`, or `awaiting_reply`) to the Workflow Database before the workflow terminates. |
| 20 | **End** | Default LangGraph termination node. Ends the workflow execution. |

## External Tools

| # | Tool Name | Description |
|---|-----------|-------------|
| 1 | **Gmail Inbox** | The monitored Gmail mailbox from which the Email Ingester polls new incoming requests every 120 seconds. |
| 2 | **Gmail Service** | Sends feedback emails to requesters after validation failures or whenever user input is required. |
| 3 | **Email Ingester** | A standalone Python service that polls the Gmail Inbox every 120 seconds, stores newly received emails in the Workflow Database, and notifies the Workflow Trigger. |
| 4 | **Workflow Trigger** | Starts a new LangGraph workflow whenever the Email Ingester detects and stores a new email. |
| 5 | **Workflow Database** | The central persistent storage for emails, workflow state, extracted fields, validation feedback, reply history, and request statuses. It serves as the system's source of truth. |
| 6 | **Information Extraction LLM** | Extracts structured information from email content, including request type, POS code, POS name, OTP number, and error messages. It is only responsible for extraction and never performs validation or routing. |
| 7 | **Active Directory Service (Mock)** | A CSV-based mock of an Active Directory used to verify whether a sender is authorized and to retrieve associated metadata such as region. |
| 8 | **SNOC Service (Mock)** | A mock implementation of the SNOC platform. It provides business APIs for request execution (VPN, OTP, password reset, account unlock) and receives escalation alerts. It also simulates backend state changes in the database. |
| 9 | **Workflow Logger** | A centralized logging service that records structured JSON logs for every node execution, including execution metadata, duration, outcome, and diagnostic details. |

---

# Technologies

## Email Platform (currently Gmail)

Receives customer requests.

Examples:

* Unlock account
* Reset password
* OTP issues
* Login errors

At Djezzy this is the **Djezzy corporate email platform** (see [Djezzy Integration](#gz-integration)).

---

## Python Email Ingester

A standalone Python process continuously polls Gmail.

Polling interval:

120 seconds

Responsibilities:

* Detect new emails
* Download raw message
* Store message in database
* Trigger LangGraph

---

## Database

Stores every request.

Stores workflow progress.

Stores extracted information.

Stores validation feedback.

Stores execution status.

Stores replies.

The database is the permanent storage layer.

---

## LangGraph

Responsible for workflow orchestration.

Each processing step is implemented as a node.

Conditional edges determine the next node.

---

## LLM

Responsible only for information extraction.

It never validates.

It never decides routing.

It never calls APIs.

Provider is configurable: Google Gemini (default) or a local OpenAI-compatible endpoint (`USE_LOCAL_LLM=true`). At Djezzy it runs on **Djezzy AI servers** (see [Djezzy Integration](#gz-integration)).

---

## Active Directory (currently Mock)

Current implementation:

CSV file

Purpose:

Verify whether the sender belongs to the organization.

Returns:

* whitelist status
* region

At Djezzy:

Real Active Directory (LDAP / Graph API), see [Djezzy Integration](#gz-integration).

---

## SNOC (currently Mock)

Current implementation:

Mock platform.

Responsibilities:

* simulate operational APIs
* receive escalation alerts
* simulate backend updates

At Djezzy:

Real SNOC platform, see [Djezzy Integration](#gz-integration).

---

# Email Lifecycle

```
Gmail
↓

Python Ingester

↓

Database

↓

LangGraph

↓

Validation

↓

Business API

↓

Completed
```

---

# Database Schema

Every email contains at least:

```text
email_id
requester_email
subject
body
raw_email
timestamp
status
replies_count
```

Additional fields become populated during processing.

---

# LangGraph State

The state contains the following fields.

```text
email_id
workflow_id
request_type
pos_code
pos_name
otp_number
error_message
requester_email
subject
body
raw_email
timestamp
status
reply_to
region
whitelisted
validation_passed
feedback
replies_count
```

Description of every field.

## email_id

Unique email identifier.

---

## workflow_id

Unique identifier for the workflow run, used to group all logs of one execution.

---

## request_type

Examples:

* Unlock Account
* Password Reset
* OTP Issue
* POS Registration

Initially empty.

Filled by the Extraction node.

---

## pos_code

POS identifier extracted from the email.

Initially empty.

---

## pos_name

Human-readable POS name.

Initially empty.

---

## otp_number

OTP supplied by the requester.

Initially empty.

---

## error_message

Any application error included by the requester.

Initially empty.

---

## requester_email

Sender email.

Loaded directly from the database.

---

## subject

Email subject.

Loaded from database.

---

## body

Plain email body.

Loaded from database.

---

## raw_email

Original MIME message.

Stored for traceability.

---

## timestamp

Reception timestamp.

---

## status

Workflow status.

Possible values may include:

* received
* processing
* awaiting_reply
* completed
* escalated
* failed

---

## reply_to

Reference to original email.

Only populated when processing replies.

---

## region

Obtained from Active Directory.

---

## whitelisted

Boolean.

True if sender exists inside Active Directory.

---

## validation_passed

Boolean.

True if the deterministic validation run succeeded.

---

## feedback

Validation feedback sent to the requester.

Example:

```
POS code is missing.

OTP must contain six digits.
```

---

## replies_count

Number of replies already received for this request.

---

# Complete Workflow

## Step 1

Receive Email

A customer sends an email.

Example:

```
My account is locked.

Please unlock it.

POS 31254
```

---

## Step 2

Python Ingester

Runs every 120 seconds.

Responsibilities:

* detect unread emails
* download email
* store email
* initialize request

Database writes:

```
status = received

replies_count = 0
```

Then:

Trigger LangGraph.

---

## Step 3

Start Node

Entry point.

No business logic.

Immediately forwards execution.

---

## Step 4

Read Email From Database

Reads the newly inserted request.

Creates the LangGraph state.

This is the initial state for the workflow.

---

## Step 5

Check Whitelist

Tool:

Mock Active Directory

Lookup key:

```
requester_email
```

If found:

```
whitelisted = true
```

Also retrieves:

```
region
```

Writes updated values into database.

Decision:

Not whitelisted

↓

Escalate

Whitelisted

↓

Continue

---

## Step 6

Check Reply

Determine whether the email is:

* new request
* reply

---

### New Request

Proceed to extraction.

---

### Reply

Retrieve the original request using the reply reference.

Load the **original request state** from the database.

This preserves all previously extracted fields.

Example:

Current state:

```
request_type = Unlock Account

pos_code = 31254

otp_number = null
```

Reply:

```
OTP: 482931
```

The extraction node should **only populate fields that are still empty**.

Previously extracted and validated values must never be overwritten.

Decision:

If

```
replies_count < 3
```

(the third reply escalates — at most 2 reply cycles are accepted):

Continue.

Otherwise:

Escalate.

---

## Step 7

Extraction

Tool:

LLM

Input:

Current LangGraph state.

Current email subject.

Current email body.

Extraction strategy:

Only missing fields should be extracted.

Existing populated fields must remain unchanged.

Fields to extract:

```
request_type

pos_code

pos_name

otp_number

error_message
```

If extraction fails:

Escalate.

Otherwise:

Continue.

---

## Step 8

Validation

Validation is deterministic.

No LLM.

Possible checks include:

* required fields exist
* POS format
* OTP format
* request type validity
* business rules
* consistency

Valid fields are written into the database.

Invalid fields generate feedback.

Example:

```
POS code is invalid.

OTP is missing.
```

Database updates:

```
feedback

status
```

Decision:

Validation failed

↓

Send Email

Validation passed

↓

Route Request

---

## Step 9

Send Feedback Email

Uses Gmail.

Sends validation errors.

Example:

```
Your request cannot be processed.

Missing information:

- OTP

Please reply to this email with the missing information.
```

Workflow ends.

Future replies continue from the stored request.

---

## Step 10

Request Router

The workflow routes execution based on `request_type` using LangGraph conditional edges:

| request_type | → Handler Node |
|-------------|----------------|
| VPN | VPN Handler |
| OTP Issue | OTP Handler |
| Password Reset | Password Reset Handler |
| Unlock Account | Account Unlock Handler |

Each request type owns its own handler node.

---

## Step 11

Handler Nodes

Each handler calls the appropriate SNOC Service API:

Examples:

* Account Unlock Handler → SNOC unlock API
* Password Reset Handler → SNOC reset API
* OTP Handler → SNOC OTP API
* VPN Handler → SNOC VPN API

Current implementation:

Mock SNOC

Responsibilities:

Execute operation.

Update backend.

Update database.

Update status.

Workflow ends.

---

## Escalation

Escalation occurs whenever automation cannot safely continue.

Examples:

Sender not whitelisted.

Extraction failure.

Too many replies.

Unexpected system failure.

The node creates an alert inside SNOC.

The supervisors are then notified by email (Send Notification Email node, using the supervisor list from `data/supervisors.csv`), and a terminal reply is sent to the requester (Send Reply Email node).

Workflow ends.

---

# Logging

Every node must generate logs.

No exceptions.

Logs are grouped using

```
workflow_id
```

This allows reconstruction of an entire workflow execution.

Each node logs:

* start
* completion
* execution time
* outcome
* metadata

Recommended schema:

```json
{
  "timestamp": "2026-07-09T14:22:15Z",
  "workflow_id": "wf_001245",
  "email_id": "email_000891",
  "node": "Extraction",
  "action": "Extract request information",
  "status": "success",
  "duration_ms": 174,
  "message": "Extraction completed successfully.",
  "details": {
    "fields_extracted": [
      "request_type",
      "pos_code",
      "otp_number"
    ],
    "missing_fields": [
      "error_message"
    ]
  }
}
```

---

# Logging Guidelines

Every log should contain:

Timestamp

Workflow ID

Email ID

Node

Action

Execution status

Execution duration

Human-readable message

Additional structured details

Logs should be machine-readable.

JSON Lines (JSONL) is recommended.

One JSON object per line.

---

# Node Responsibilities Summary

## Email Ingester

Detect emails.

Persist emails.

Trigger workflow.

---

## Load Incoming Email

Read database record.

Initialize LangGraph state.

---

## Verify Whitelist

Query Active Directory Service.

Populate `whitelisted`.

Populate `region`.

---

## Persist Whitelist Status

Write whitelist results to Workflow Database.

---

## Check Reply

Determine whether email is new request or reply.

---

## Resolve Parent Email

Identify original email via `reply_to`.

---

## Load Parent Request

Read original request from Workflow Database.

Restore previously stored state.

---

## Check Reply Limit

Verify `replies_count < 3`.

Escalate if limit exceeded.

---

## Extract Request Data

Use Information Extraction LLM.

Populate only missing fields.

Never overwrite existing validated values.

---

## Validate Request

Apply deterministic data quality and business validation rules.

Populate `feedback`.

---

## Persist Validation Results

Store validated fields and feedback in Workflow Database.

---

## Send Feedback Email

Use Gmail Service.

Notify requester of missing or invalid information.

Await corrected reply.

---

## VPN Handler

Execute VPN operations through SNOC Service APIs.

---

## OTP Handler

Execute OTP operations through SNOC Service APIs.

---

## Password Reset Handler

Execute password reset operations through SNOC Service APIs.

---

## Account Unlock Handler

Execute account unlock operations through SNOC Service APIs.

---

## Escalate Request

Notify supervisor.

Create escalation alert in SNOC Service.

---

## Send Notification Email

Notify all supervisors (from `data/supervisors.csv`) by email that a request was escalated.

---

## Persist Final Status

Write final workflow status to Workflow Database.

---

# Future Improvements

Possible future enhancements include:

Djezzy Active Directory integration (LDAP / Graph API) — see [Djezzy Integration](#gz-integration).

Real SNOC API integration (replacing the mock backend) — see [Djezzy Integration](#gz-integration).

Djezzy email platform integration (replacing the Gmail demo box).

Djezzy-hosted LLM endpoint (already supported via `USE_LOCAL_LLM`).

Confidence scores for extraction.

Retry policies.

Human approval workflows.

Workflow analytics dashboard.

Dead-letter queue for failed executions.

Parallel API execution where applicable.

Monitoring and metrics.

Authentication and authorization (SSO with Djezzy Active Directory; JWT auth already exists in the backend).

Rate limiting.

Workflow replay.

Distributed execution.

Audit dashboard.

Structured tracing using OpenTelemetry.

---

# Important Implementation Rules

1. Never let the LLM perform validation.

2. Never let the LLM decide routing.

3. Never overwrite previously validated fields during reply processing.

4. Persist important state changes to the database as soon as they occur.

5. Every node must emit structured logs.

6. Every workflow must be recoverable from the database.

7. Keep nodes independent and single-purpose.

8. The database is the authoritative source of truth.

9. LangGraph state is temporary working memory.

10. Human escalation is the fallback whenever the workflow cannot confidently continue.
