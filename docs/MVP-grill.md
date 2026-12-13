# SNOC Agentic AI Platform - Phase 1 Architecture

## Goal

Build an MVP that processes an incoming email using a locally hosted LLM, executes an agentic workflow, and stores every step for governance and auditing.

---

# Tech Stack

| Layer | Technology | Purpose |
|--------|------------|---------|
| Language | Python | Backend, AI agents, orchestration |
| Data Engineering | Scala + Apache Spark | ETL, cleaning, normalization, data quality |
| Workflow | LangGraph | Agent orchestration and workflow state |
| Backend API | FastAPI | REST API and application entry point |
| LLM Server | vLLM (preferred) or Ollama | Hosts the local open-source model |
| LLM | Qwen / Llama / Mistral (depends on provided model) | Email understanding and information extraction |
| Database | PostgreSQL | Stores operational and governance data |
| ORM | SQLAlchemy | Database access from Python |
| Email | IMAP or Microsoft Graph API | Receive emails and send replies |
| Dashboard | React (or Streamlit for MVP) | Monitoring and visualization |
| Containerization | Docker + Docker Compose | Local deployment |
| Version Control | Git + GitHub | Collaboration |

---

# Responsibilities of Each Technology

## Python

Responsible for:

- FastAPI backend
- Agent implementations
- LangGraph workflow
- Database communication
- Email communication
- Business logic

---

## Scala + Spark

Responsible for:

- Importing email datasets
- Cleaning data
- Encoding fixes
- Removing duplicates
- Normalization
- Data quality checks
- Batch analytics
- Loading clean data into PostgreSQL

---

## LangGraph

Responsible for:

- Workflow orchestration
- Managing workflow state
- Agent execution
- Retries
- Human approval
- Execution flow

---

## FastAPI

Responsible for:

- REST API
- Receiving new emails
- Starting workflows
- Returning workflow status
- Connecting frontend to backend

---

## Local LLM

Responsible for:

- Understanding email content
- Intent classification
- Entity extraction
- Returning structured JSON

The LLM never:

- Updates databases
- Makes authorization decisions
- Calls SNOC APIs

---

## PostgreSQL

Stores:

- Users
- Emails
- Requests
- Workflow executions
- Audit logs
- Governance metadata
- Business rules
- Agent outputs

---

## React Dashboard

Displays:

- Incoming emails
- Current workflow
- Request status
- Audit logs
- Governance KPIs

---

# High-Level Architecture

```mermaid
flowchart TD

    A[Email Listener] --> B[Workflow Orchestrator]

    B --> C[Identity Agent]
    B --> D[Request Understanding Agent]
    B --> E[Governance Agent]

    C --> F[Shared Workflow Context]
    D --> F
    E --> F

    F --> G[Validation Agent]
    G --> H[Policy Agent]
    H --> I[Decision Agent]

    I -->|Approved| J[Action Agent]
    I -->|Rejected / Low Confidence| K[Escalation Agent]

    J --> L[SNOC Platform]
    K --> M[Human Operator]

    L --> N[Confirmation Agent]
    N --> O[Send Reply Email]

    J --> P[Audit Agent]
    K --> P

    P --> Q[(Governance Database)]

    B --> R[(Workflow Database)]
    F --> R
```

---

# Enterprise Architecture

```mermaid
flowchart LR

    subgraph Trigger
        A[Exchange / Outlook]
        B[Email Listener]
    end

    subgraph Orchestration
        C[Workflow Orchestrator]
        D[Workflow State]
    end

    subgraph AI Agents
        E[Identity Agent]
        F[Request Agent]
        G[Validation Agent]
        H[Policy Agent]
        I[Governance Agent]
        J[Decision Agent]
        K[Action Agent]
        L[Audit Agent]
        M[Escalation Agent]
    end

    subgraph Enterprise Systems
        N[(User Directory)]
        O[(Business Rules)]
        P[(SNOC Database)]
        Q[(Governance Database)]
        R[(Audit Logs)]
    end

    subgraph Humans
        S[Support Engineer]
    end

    A --> B
    B --> C
    C --> D

    D --> E
    D --> F
    D --> G
    D --> H
    D --> I

    E --> N
    H --> O
    G --> P

    E --> D
    F --> D
    G --> D
    H --> D
    I --> D

    D --> J

    J -->|Execute| K
    J -->|Escalate| M

    K --> P
    K --> L

    M --> S
    M --> L

    L --> R
    I --> Q
```

---

# Workflow Sequence

```mermaid
sequenceDiagram

    participant User
    participant Email
    participant Orchestrator
    participant RequestAgent
    participant Validation
    participant Decision
    participant Action
    participant Audit
    participant DB

    User->>Email: Send Email

    Email->>Orchestrator: New Email Event

    Orchestrator->>RequestAgent: Extract Intent

    RequestAgent-->>Orchestrator: Structured JSON

    Orchestrator->>Validation: Validate Request

    Validation-->>Orchestrator: Validation Result

    Orchestrator->>Decision: Can Execute?

    Decision-->>Orchestrator: Decision

    alt Approved

        Orchestrator->>Action: Execute Request

        Action->>DB: Update Data

    else Escalated

        Orchestrator->>DB: Create Review Task

    end

    Orchestrator->>Audit: Log Execution

    Audit->>DB: Save Logs
```

---

# Phase 1 Scope

The first milestone should demonstrate the complete workflow without connecting to the real SNOC platform.

## Included

- Local LLM running
- Email listener
- Workflow orchestrator
- Request Agent
- Validation
- PostgreSQL
- Audit logging
- Dashboard
- Scala ETL

## Not Included

- Identity Agent
- Policy Agent
- Action Agent
- Real SNOC integration
- Human approval
- Advanced governance rules

---

# Suggested Repository Structure

```
snoc-agentic/

│
├── backend/
│
├── agents/
│   ├── request_agent/
│   ├── validation_agent/
│   ├── governance_agent/
│   └── audit_agent/
│
├── workflows/
│
├── spark/
│
├── frontend/
│
├── database/
│
├── prompts/
│
├── docker/
│
├── docs/
│
├── docker-compose.yml
│
└── README.md
```

---

# Phase 1 Deliverables

- Local LLM inference server
- FastAPI backend
- LangGraph workflow
- Request understanding agent
- PostgreSQL schema
- Scala Spark ETL pipeline
- Basic React dashboard
- Docker Compose environment
- End-to-end processing from email to audit log