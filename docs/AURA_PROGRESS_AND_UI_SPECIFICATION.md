# AURA — System Progress Audit & Complete 10-Screen UI/UX Blueprint

> **Document Type:** Technical Progress Report & UI/UX Design System Specification  
> **System Name:** AURA (AI-Powered User Retention Analytics)  
> **Version:** 1.0.0-PROD-SPEC  
> **Generated:** November 2026  
> **Target Audience:** Engineering, Product, UI/UX Designers, Stakeholders

---

## 1. Executive Summary & Architecture Status

AURA is an enterprise-grade, local-first customer retention intelligence platform. It fuses **supervised machine learning** (cost-constrained churn prediction), **multi-agent orchestration** (5-agent durable LangGraph workflow with human-in-the-loop interruption), **multi-criteria optimization (MCIA)**, and **observational causal graph analysis (NetworkX)** within a secure **multi-tenant FastAPI backend** and **Streamlit workspace**.

```mermaid
graph TD
    subgraph ClientLayer ["Presentation & Interaction Layer"]
        UI["Streamlit Workspace (10 Pages)"]
        Landing["Landing & Multi-Tenant Auth"]
    end

    subgraph APILayer ["FastAPI Gateway & Security"]
        Router["REST Endpoints & WebSocket (/api/events)"]
        AuthMiddleware["JWT Bearer + scrypt Password Hashing"]
        TenantGuard["Tenant Isolation & RBAC (Owner/Admin/Approver/Viewer)"]
    end

    subgraph LogicLayer ["Intelligence & Decision Core"]
        MLInference["XGBoost Cost-Constrained Model (Threshold 0.38)"]
        GraphEngine["NetworkX Dynamic Customer-Event Graph Engine"]
        MCIAEngine["Multi-Criteria Decision Optimizer (M/T/R/F)"]
        LangGraphWorkflow["5-Agent Durable Workflow (SQLite Checkpointer)"]
    end

    subgraph AgentSwarm ["LangGraph Multi-Agent Team"]
        DetectAgent["1. Detect Agent (Signals & Degradation)"]
        DiagnoseAgent["2. Diagnose Agent (Hypotheses & LLM Root Cause)"]
        PredictAgent["3. Predict Agent (Risk Inference)"]
        StrategyAgent["4. Strategy Agent (MCIA Candidate Ranking)"]
        Interrupt["⚡ Human Approval Interrupt"]
        ExecuteAgent["5. Execute Agent (Simulated Action Dispatch)"]
    end

    subgraph DataLayer ["Persistence & External Gateways"]
        DB[(SQLAlchemy 2.0 + SQLite / PostgreSQL)]
        LLMGateway["Optional LLM Gateway (Privacy Scrubber & Fallbacks)"]
        FedNode["Federated Learning Node (Architectural Module)"]
    end

    UI --> Router
    Landing --> Router
    Router --> AuthMiddleware --> TenantGuard
    TenantGuard --> MLInference
    TenantGuard --> GraphEngine
    TenantGuard --> MCIAEngine
    TenantGuard --> LangGraphWorkflow

    LangGraphWorkflow --> DetectAgent --> DiagnoseAgent --> PredictAgent --> StrategyAgent --> Interrupt --> ExecuteAgent
    DiagnoseAgent -.-> LLMGateway
    StrategyAgent -.-> LLMGateway
    LangGraphWorkflow --> DB
    Router --> DB
```

---

## 2. Comprehensive Progress Audit Across All Pillars

The system's functional foundations are firmly implemented and verified. The major gap is visual UI/UX layout maturity, interactive data visualization components, and true decentralized federated learning execution.

| Pillar | Completion % | Implementation Status | Key Achievements | Outstanding Items |
| :--- | :---: | :--- | :--- | :--- |
| **Backend & APIs** | **95%** | Production-ready | 28 REST endpoints, WebSockets, multi-tenant RBAC, Alembic migrations, database schemas | Webhook subscriptions, automated tenant backup export |
| **Database & Persistence** | **95%** | Production-ready | SQLAlchemy 2.0 models (15 tables), SQLite/PostgreSQL support, scrypt password hashing | TimescaleDB partitioning for million-row event timelines |
| **ML Engine** | **95%** | Production-ready | 3 models evaluated (LR, RF, XGBoost), 34 input features, Stratified CV, 0.38 operational threshold (20% capacity constraint) | Online model retraining trigger, SHAP force-plot API integration |
| **AI Agents & Orchestration** | **90%** | Production-ready | 5 LangGraph agents (Detect, Diagnose, Predict, Strategy, Execute), SQLite checkpointer, durable pause/resume interrupt | Multi-customer batch graph execution visualization |
| **LLM Gateway & AI** | **85%** | Functional | PII scrubber (customer IDs omitted), provider abstraction, token budget limiter, deterministic fallback | Support for streaming responses, fine-tuned domain prompts |
| **Frontend Functionality** | **75%** | Functional | Streamlit state handling, API client, customer search, paginated tables, approval controls | Component re-renders, responsiveness, modern aesthetics |
| **Frontend UI/UX Polish** | **35%** | Prototype | Functional default Streamlit components, basic CSS theming | Complete custom enterprise UI, animations, modern cards, visual polish |
| **Federated Learning** | **15%** | Roadmap Module | Multi-tenant schema isolation, local dataset storage per tenant | Decentralized Flower/FedAvg training rounds, privacy budget ($\epsilon, \delta$) |

---

## 3. Deep-Dive Status by Component

### 3.1. Machine Learning & Operational Threshold Tuning
- **Dataset:** 12,000 synthetic records with 36 raw columns (34 input features, `customer_id` identifier, and binary `churn` target). 9,600 training rows, 2,400 held-out test rows.
- **Model Selection:** Stratified 3-fold cross-validation on the 9,600 training split:
  - *Logistic Regression:* CV ROC-AUC `0.6171`
  - *Random Forest:* CV ROC-AUC `0.6140`
  - *XGBoost (Winner):* CV ROC-AUC `0.6278`
- **Cost-Constrained Thresholding:** Standard `0.50` threshold yielded poor recall (`10.19%`). An operational threshold of `0.38` was derived using training-only out-of-fold (OOF) predictions under an explicit **20% outreach capacity constraint**:
  - Precision: `49.22%`
  - Recall: `31.56%`
  - F1-Score: `0.3846`
  - Specificity: `86.67%`
  - Flagged Population: `18.63%` (well within capacity)
  - Brier Diagnostic Score: `0.1949`

### 3.2. Multi-Agent LangGraph Orchestration
- **Durable Checkpointing:** Uses `langgraph.checkpoint.sqlite.SqliteSaver` in `backend/orchestrator/workflow.py`. Workflows can pause indefinitely and resume across backend restarts.
- **Human-in-the-Loop Interrupt:** After the Strategy agent scores and generates retention recommendations, the graph raises `interrupt({"pending_recommendations": [...]})`.
- **RBAC Gated Resume:** Only users with `owner`, `admin`, or `approver` roles can POST `/api/recommendations/{id}/approve` or `/reject`. Approvals resume the graph state into the `Execute` agent, which records an idempotent simulated dispatch.

### 3.3. Multi-Criteria Intervention Analysis (MCIA)
- Computes normalized utility scores across 4 competing operational dimensions:
  $$\text{Score} = w_m \cdot M + w_t \cdot T + w_r \cdot R + w_f \cdot F$$
  - **Money ($M$):** Cost-efficiency and margin protection.
  - **Time ($T$):** Speed of deployment and immediacy of impact.
  - **Relationship ($R$):** Positive touchpoint and brand sentiment impact.
  - **Feasibility ($F$):** Technical and organizational ease of execution.
- Configurable per tenant with constraint: $w_m + w_t + w_r + w_f = 1.0$.

### 3.4. Causal & Graph Engine
- Synthesizes an observational graph using **NetworkX** (`backend/graph_engine/customer_graph.py`).
- Connects customer node to simulated behavioral event nodes: Plan Modifications, Support Tickets, Payment Anomalies, Usage Degradation.
- Computes betweenness centrality and behavioral traversal pathways.

### 3.5. Federated Learning Status (Honest Assessment)
- **Current State:** AURA has tenant database isolation (each organization owns its customers, events, and recommendations). However, model training is currently centralized.
- **Target Design:** A privacy-preserving decentralized learning framework (e.g., using Flower or PySyft) where tenant nodes train local gradient updates and send weight differentials to a central aggregator using **Federated Averaging (FedAvg)** with Differential Privacy noise.

---

## 4. Design System & Visual Guidelines

To elevate AURA from a basic Streamlit script to a modern, high-density intelligence application, the UI should follow these strict design guidelines:

### 4.1. Color Palette (Obsidian Executive Theme)
- **Background Deep:** `#0B0E14` (Deep Space Obsidian)
- **Surface Elevation 1 (Cards/Panels):** `#151921` (Titanium Grey)
- **Surface Elevation 2 (Hover/Active):** `#1E2430`
- **Border / Divider:** `#2B3245` (Subtle 1px borders)
- **Primary Accent:** `#6366F1` (Electric Indigo / Violet)
- **Secondary Accent:** `#06B6D4` (Cyber Cyan)
- **Success / Retained:** `#10B981` (Emerald Green)
- **Warning / Medium Risk:** `#F59E0B` (Amber Orange)
- **Danger / High Churn Risk:** `#EF4444` (Crimson Red)
- **Text Primary:** `#F8FAFC` (Slate 50)
- **Text Secondary / Muted:** `#94A3B8` (Slate 400)

### 4.2. Typography & Layout Structure
- **Headers:** Clean Sans-Serif (`Inter`, `Plus Jakarta Sans`, or `Segoe UI`) with tight tracking (`-0.02em`).
- **Data / Metrics / IDs:** Monospace font (`JetBrains Mono`, `Fira Code`) for `customer_id`, confidence percentages, probabilities, and timestamps.
- **Density:** High-density enterprise dashboard with collapsible sidebars, clear visual hierarchy, badge pills, and zero unnecessary whitespace.

---

## 5. Blueprint & Wireframes for All 10 Screens

---

### Screen 0: Landing & Multi-Tenant Authentication

#### Screen Purpose & User Journey
The initial entry point for prospects, team members, and enterprise administrators. Allows instant sign-in, self-service organization creation (tenant provisioning), and multiple-organization account resolution.

#### Visual Wireframe
```text
+-----------------------------------------------------------------------------------------------------------------+
|  ◈ AURA  AI-Powered Retention Intelligence                     [Docs]  [System Health: OK]  [Contact Support]   |
+-----------------------------------------------------------------------------------------------------------------+
|                                                                                                                 |
|   LEFT COLUMN (Platform Value Proposition)                RIGHT COLUMN (Authentication Card)                   |
|                                                          +---------------------------------------------------+ |
|   ◈ AURA                                                 |   [  ● Sign In  ]      [  Create Organization  ]  | |
|   Predictive Churn Intelligence & Multi-Agent            +---------------------------------------------------+ |
|   Intervention Orchestration                             |                                                   | |
|                                                          |   Work Email                                      | |
|   • Cost-Constrained ML Inference (XGBoost @ 0.38)       |   [ alex.morgan@enterprise.com                  ] | |
|   • 5-Agent LangGraph Swarm with Human Interrupt         |                                                   | |
|   • Multi-Criteria Decision Optimization (MCIA)          |   Password                                        | |
|   • Dynamic Observational Causal Graph Analysis          |   [ **********************************          ] | |
|                                                          |                                                   | |
|   +--------------------------------------------------+   |   Organization (Select if multi-tenant)           | |
|   | Live Demo Stats:                                 |   |   [ Veritas Technologies Ltd.                 ▼ ] | |
|   | • 12,000 Validated Customer Records              |   |                                                   | |
|   | • 86.7% Specificity on Held-Out Test Set         |   |   [  Sign In to Workspace  →                    ] | |
|   | • $1.42M Protected Recurring Revenue (Simulated) |   |                                                   | |
|   +--------------------------------------------------+   |   Forgot password?  ·  SSO Authentication         | |
|                                                          +---------------------------------------------------+ |
|   [ Explore Live Documentation ] [ View Architecture ]                                                          |
+-----------------------------------------------------------------------------------------------------------------+
|  Privacy-Preserving Multi-Tenancy · scrypt Encryption · RBAC Enforced · AURA v1.0.0                             |
+-----------------------------------------------------------------------------------------------------------------+
```

#### Component & Data Specifications
- **Left Panel:** Hero badge `<div class="aura-eyebrow">ENTERPRISE RETENTION</div>`, high-impact copy, live synthetic performance benchmarks.
- **Right Panel (Tabbed Card):**
  - **Tab 1: Sign In:** Email, password, conditional organization dropdown (if user belongs to $>1$ tenants, handling HTTP 409 multi-tenant responses).
  - **Tab 2: Create Organization:** Full name, work email, password, organization name, industry vertical (Fintech, SaaS, E-Commerce, Healthcare).
- **Backend Handlers:** `POST /api/auth/login` and `POST /api/auth/signup`. Sets secure Bearer token in state.

---

### Screen 1: Dashboard (Executive Retention Intelligence)

#### Screen Purpose & User Journey
The operational cockpit for C-level executives, VP of Customer Success, and Retention Managers. Gives an immediate pulse of overall customer health, ARR at risk, outreach capacity utilization, and pending intervention approvals.

#### Visual Wireframe
```text
+-----------------------------------------------------------------------------------------------------------------+
|  ◈ AURA | Workspace: Veritas Tech  | User: Prajwal (Owner)               [Live Stream ●]  [Refresh]  [Sign Out] |
+-----------------------------------------------------------------------------------------------------------------+
|  SIDEBAR           DASHBOARD — EXECUTIVE OVERVIEW                                                               |
|  [● Overview   ]   Overview metrics derived from active tenant database & cost-constrained inference              |
|  [  Customers  ]  +-----------------+ +-----------------+ +-----------------+ +-----------------+              |
|  [  Profile    ]  | TOTAL CUSTOMERS | | HIGH CHURN RISK | | CAPACITY STATUS | | PENDING ACTIONS |              |
|  [  History    ]  | 12,000          | | 2,236 (18.6%)   | | 18.6% / 20.0%   | | 14 Actions      |              |
|  [  Causal     ]  | +120 this month | | Threshold: 0.38 | | Optimal Budget  | | Requires Review |              |
|  [  Retention  ]  +-----------------+ +-----------------+ +-----------------+ +-----------------+              |
|  [  Agents     ]                                                                                                |
|  [  Federated  ]  +--------------------------------------------+ +--------------------------------------------+ |
|  [  Reports    ]  | CHURN RISK SCORE DISTRIBUTION              | | RETENTION ACTION PIPELINE (MCIA)           | |
|  [  Settings   ]  | [Bar Chart: 0.0-0.2 | 0.2-0.38 | 0.38-1.0] | | • Contract Restructure (8 pending)         | |
|                   | Low: 65%  | Medium: 16%  | High: 19%       | | • Executive Sponsor Call (4 pending)       | |
|                   | [======== High Risk: 2,236 ========]       | | • Feature Enablement Workshop (2 pending)  | |
|                   +--------------------------------------------+ +--------------------------------------------+ |
|                                                                                                                 |
|                   +-------------------------------------------------------------------------------------------+ |
|                   | RECENT HIGH-PRIORITY WORKFLOW RUNS                                                        | |
|                   | Customer ID  | Segment    | Risk Prob | Top Recommended Action   | Status      | Action   | |
|                   | CUST_00012   | Enterprise | 0.842     | Premium SLA Addendum     | Paused (HR) | [Review] | |
|                   | CUST_00481   | SMB Tier 1 | 0.761     | Price Discount 15%       | Approved    | [Trace]  | |
|                   | CUST_01092   | Mid-Market | 0.694     | Technical Onboarding V2  | Executed    | [View]   | |
|                   +-------------------------------------------------------------------------------------------+ |
+-----------------------------------------------------------------------------------------------------------------+
```

#### Component & Data Specifications
- **KPI Metrics Ribbon:**
  - `Total Customers`: Total database rows for tenant.
  - `High Risk Count`: Number of customers with probability $\ge$ operational threshold ($0.38$).
  - `Capacity Meter`: Progress bar showing flagged customers vs configured contact capacity rate ($20\%$).
  - `Pending Human Approvals`: Number of recommendations awaiting review.
- **Charts:**
  - Risk distribution histogram with vertical reference line at threshold `0.38`.
  - Segment vulnerability breakdown (Enterprise vs Mid-Market vs SMB).
- **Backend Handlers:** `GET /api/dashboard/overview`, `GET /api/reports/overview`.

---

### Screen 2: Customers (Directory & Risk Matrix)

#### Screen Purpose & User Journey
Allows Customer Success reps and retention analysts to search, filter, and triage the entire customer base. Supports instant drill-down into any account's profile and multi-customer batch analysis.

#### Visual Wireframe
```text
+-----------------------------------------------------------------------------------------------------------------+
|  CUSTOMERS DIRECTORY & RISK TRIAGE MATRIX                                                                       |
|  Search and inspect customer records, predicted risk levels, and behavioral attributes.                         |
+-----------------------------------------------------------------------------------------------------------------+
|  SEARCH & ADVANCED FILTERS                                                                                      |
|  [ Q Search Customer ID, Company Name...     ]  Segment: [ All Segments ▼ ]  Risk Tier: [ High Risk (≥0.38) ▼ ] |
|  Contract: [ Month-to-Month ▼ ]  Support Tickets: [ > 3 Tickets ▼ ]  Sorting: [ Highest Risk First            ▼ ] |
+-----------------------------------------------------------------------------------------------------------------+
|  CUSTOMER RECORDS (Showing 1-25 of 2,236 matching accounts)                       [Batch Analyze Selected]     |
|  [ ] | Customer ID | Tenure | Monthly Spend | Tickets | Churn Prob | Risk Tier | Action Recommended | Profile  |
|  [✓] | CUST_00001  | 14 mos | $3,450 / mo   |    5    |   0.782    | CRITICAL  | VIP Concierge Call | [Open →] |
|  [✓] | CUST_00045  |  6 mos | $1,200 / mo   |    7    |   0.741    | HIGH      | Onboarding Review  | [Open →] |
|  [ ] | CUST_00109  | 24 mos | $8,900 / mo   |    2    |   0.593    | HIGH      | Contract Renewal   | [Open →] |
|  [ ] | CUST_00234  |  3 mos |   $450 / mo   |    4    |   0.412    | HIGH      | Product Training   | [Open →] |
|  [ ] | CUST_00582  | 36 mos | $2,100 / mo   |    0    |   0.124    | LOW       | None (Stable)      | [Open →] |
+-----------------------------------------------------------------------------------------------------------------+
|  Pagination: [First] [Prev]  Page 1 of 90  [Next] [Last]                 Rows per page: [ 25 ▼ ]                |
+-----------------------------------------------------------------------------------------------------------------+
```

#### Component & Data Specifications
- **Filters Bar:** Text search input, segment selector, risk tier filter (`All`, `High (>=0.38)`, `Medium (0.20-0.37)`, `Low (<0.20)`), sort selector.
- **Data Table:** Sticky header table with colored badge pills (`Critical`, `High`, `Medium`, `Low`), sparkline bars representing spend and ticket frequency, and direct action button `[Open Profile]`.
- **Batch Processing Action:** Multi-select checkbox with button `Batch Run 5-Agent Analysis` for selected cohort.
- **Backend Handlers:** `GET /api/customers?skip=0&limit=25&query=...&risk_level=high&sort=probability_desc`.

---

### Screen 3: Churn History & Audit Activity

#### Screen Purpose & User Journey
Provides an unalterable audit log and historical ledger of all platform events: workflow executions, ML inference scores, human approvals/rejections, simulated action executions, and post-intervention outcome observations.

#### Visual Wireframe
```text
+-----------------------------------------------------------------------------------------------------------------+
|  CHURN HISTORY & AUDIT ACTIVITY LEDGER                                                                          |
|  Immutable log of workflow runs, agent executions, human approvals, and real-world observed outcomes.          |
+-----------------------------------------------------------------------------------------------------------------+
|  FILTER LOGS BY:  Event Type: [ All Events ▼ ]   Date Range: [ Past 30 Days ▼ ]   User: [ All Users ▼ ]         |
+-----------------------------------------------------------------------------------------------------------------+
|  TIMELINE FEED                                                                                                  |
|                                                                                                                 |
|  ● 2026-11-29 09:45 UTC  |  ACTION SIMULATION EXECUTED                                                          |
|    Target: CUST_00001 (Veritas)  ·  Executor: Prajwal (Owner)  ·  Status: SUCCESS                               |
|    Action: "Executive Sponsor Check-In" dispatch logged. Simulated outreach packet delivered.                   |
|    [View Execution Details]  [Record Real-World Outcome]                                                       |
|                                                                                                                 |
|  ● 2026-11-29 09:42 UTC  |  HUMAN INTERRUPT: RECOMMENDATION APPROVED                                            |
|    Reviewer: Prajwal (Owner)  ·  Action ID: ACT_CONC_01  ·  MCIA Utility Score: 0.842                              |
|    Decision Rationale: "Customer has $3,450 MRR and elevated support tickets; executive sponsor justified."     |
|                                                                                                                 |
|  ● 2026-11-29 09:40 UTC  |  5-AGENT WORKFLOW COMPLETED (PAUSED FOR APPROVAL)                                    |
|    Customer: CUST_00001  ·  Run ID: 903d72c9...  ·  Predicted Churn Prob: 0.782                                 |
|    Agents executed: Detect (6 signals) → Diagnose (LLM Root Cause) → Predict (XGB) → Strategy (3 proposals)     |
|    [Inspect Workflow Trace]                                                                                     |
|                                                                                                                 |
|  ● 2026-11-28 14:15 UTC  |  OBSERVED OUTCOME RECORDED                                                           |
|    Target: CUST_00481  ·  Recorded by: Sarah (Admin)  ·  Outcome: CUSTOMER RETAINED (12-Mo Renewal)             |
|    Notes: "Client accepted discount restructuring and signed annual agreement."                                 |
+-----------------------------------------------------------------------------------------------------------------+
|  [ Download Complete Audit Log (CSV) ] [ Export JSON Event Stream ]                                             |
+-----------------------------------------------------------------------------------------------------------------+
```

#### Component & Data Specifications
- **Activity Filter Ribbon:** Filter by `Workflow Run`, `Approval`, `Rejection`, `Execution`, `Outcome Recorded`.
- **Timeline Card:** Visual icons, timestamps, actor attribution, customer badge, and expandable payload inspector.
- **Outcome Recorder Modal:** Allows CS reps to manually record whether the customer actually churned or stayed after the intervention.
- **Backend Handlers:** `GET /api/audit`, `GET /api/interventions`, `POST /api/interventions/{id}/outcome`.

---

### Screen 4: Causal Explorer (Dynamic Behavioral Graph)

#### Screen Purpose & User Journey
Enables data scientists and retention strategists to inspect the complex behavioral web of a customer. Uses NetworkX to map interactions between plan changes, payment issues, feature usage drops, and support escalations.

#### Visual Wireframe
```text
+-----------------------------------------------------------------------------------------------------------------+
|  CAUSAL EXPLORER — OBSERVATIONAL CUSTOMER-EVENT GRAPH                                                           |
|  Descriptive graph traversal. Edge connections highlight co-occurring synthetic events and behavioral friction. |
+-----------------------------------------------------------------------------------------------------------------+
|  Active Customer: [ CUST_00001 - Enterprise Tech Solutions  ▼ ]     Graph Layout: [ Force-Directed Spring 2D ▼ ] |
|  [!] Disclaimer: Observational representation. Edges do not prove causal counterfactuals without RCT validation.|
+-----------------------------------------------------------------------------------------------------------------+
|                                                                                                                 |
|   INTERACTIVE GRAPH CANVAS                                        NODE ATTRIBUTE & EVENT DETAILS                |
|                                                                  +--------------------------------------------+ |
|            (Usage Drop: -42%)                                    | Selected Node: Payment Failed (Event #4)   | |
|                   \                                              | Timestamp: 2026-10-14 11:20:00 UTC         | |
|                    \ (Strong association)                        | Category: Financial Friction               | |
|                     ▼                                            | Severity: HIGH                             | |
|              [ CUST_00001 ] ────► (Support Ticket: Escalated)    | Impact on Risk: +0.14 Probability Shift    | |
|                     ▲                    /                       +--------------------------------------------+ |
|                    /                    /                        | Feature Attribution (SHAP Alignment):      | |
|                   /                    ▼                         | 1. Monthly Charges: +0.24                  | |
|       (Payment Failed) ◄── (Contract: Month-to-Month)            | 2. Tech Support Calls: +0.18               | |
|                                                                  | 3. Contract Type: +0.15                    | |
|   [ Zoom In + ] [ Zoom Out - ] [ Reset View ] [ Pan ]            +--------------------------------------------+ |
|                                                                                                                 |
+-----------------------------------------------------------------------------------------------------------------+
|  CHRONOLOGICAL EVENT TIMELINE WATERFALL                                                                         |
|  Month 1: Onboarding Ok ──► Month 6: Usage Drop (-15%) ──► Month 8: Ticket Escalated ──► Month 10: Churn Flag  |
+-----------------------------------------------------------------------------------------------------------------+
```

#### Component & Data Specifications
- **Graph Visualization:** Plotly / Cytoscape force-directed graph with distinct node colors:
  - Blue node: Customer root entity.
  - Red nodes: Negative friction events (Payment failure, SLA breach).
  - Yellow nodes: Usage drops and disengagement patterns.
  - Green nodes: Positive interventions (Support resolved, discount applied).
- **Edge Weight Indicators:** Thickness indicates co-occurrence frequency and temporal proximity.
- **Event Waterfall:** Horizontal chronological timeline at the bottom showing how events chained together over the customer's tenure.
- **Backend Handlers:** `GET /api/customers/{customer_id}/graph`, `GET /api/customers/{customer_id}/events`.

---

### Screen 5: Retention Action (Retention Center & MCIA Decision Support)

#### Screen Purpose & User Journey
The decision headquarters for authorized personnel (Owners, Admins, Approvers). Reviews prioritized retention recommendations generated by the Strategy Agent, evaluates their multi-criteria trade-offs, and issues 1-click approvals or rejections.

#### Visual Wireframe
```text
+-----------------------------------------------------------------------------------------------------------------+
|  RETENTION ACTION CENTER — MULTI-CRITERIA DECISION SUPPORT (MCIA)                                              |
|  Review, prioritize, and approve proposed retention actions ranked by weighted Money/Time/Relation/Feasibility. |
+-----------------------------------------------------------------------------------------------------------------+
|  TENANT MCIA WEIGHTS: Money (25%) | Time (25%) | Relation (25%) | Feasibility (25%)         [Adjust Weights ⚙]      |
+-----------------------------------------------------------------------------------------------------------------+
|  PENDING ACTION CARDS (3 Awaiting Human Approval)                                                               |
|                                                                                                                 |
|  +------------------------------------------------------------------------------------------------------------+ |
|  | #1: EXECUTIVE SPONSOR INTERVENTION                              [ MCIA Score: 0.842 / 1.0 ] [ HIGH PRIORITY ] | |
|  | Customer: CUST_00001 (ARR: $41,400 | Churn Risk: 78.2%)         Estimated Direct Cost: $250.00             | |
|  | Rationale: High-value account suffering multiple unresolved technical support tickets. C-suite touchpoint.  | |
|  |                                                                                                            | |
|  | MCIA TRADEOFF RADAR:                                                                                       | |
|  | • Money (Cost Efficiency):    [========--] 80%   • Relationship Impact:    [==========] 95%               | |
|  | • Time (Execution Speed):     [======----] 60%   • Technical Feasibility:  [==========] 100%              | |
|  |                                                                                                            | |
|  | Review Confirmation: [✓] I have verified account eligibility and budget allocation.                        | |
|  | [  ✓ Approve & Execute Simulation  ]              [  ✕ Reject Recommendation  ]                            | |
|  +------------------------------------------------------------------------------------------------------------+ |
|                                                                                                                 |
|  +------------------------------------------------------------------------------------------------------------+ |
|  | #2: PROACTIVE 15% ANNUAL CONTRACT DISCOUNT                      [ MCIA Score: 0.715 / 1.0 ] [ MEDIUM PRIORITY]| |
|  | Customer: CUST_00001  ·  Estimated Cost: $620.00 ARR Margin Reduction                                      | |
|  | Rationale: Lock in 12-month commitment to prevent month-to-month cancellation vulnerability.                 | |
|  | [  ✓ Approve & Execute Simulation  ]              [  ✕ Reject Recommendation  ]                            | |
|  +------------------------------------------------------------------------------------------------------------+ |
+-----------------------------------------------------------------------------------------------------------------+
```

#### Component & Data Specifications
- **MCIA Calibration Summary Bar:** Displays current tenant weight distribution ($w_m, w_t, w_r, w_f$) and quick shortcut to Settings.
- **Recommendation Cards:**
  - Card Header: Action name, MCIA score badge, urgency badge.
  - Account summary: Customer ID, ARR, churn probability.
  - Qualitative Rationale: Generated by Strategy Agent (LLM or deterministic fallback).
  - Four progress bars / mini-radar showing individual scores for $M$, $T$, $R$, and $F$.
  - Dual action buttons: `Approve` (triggers real LangGraph resume and simulation) and `Reject` (marks rejected, stops execution).
- **Backend Handlers:** `GET /api/recommendations`, `POST /api/recommendations/{id}/approve`, `POST /api/recommendations/{id}/reject`.

---

### Screen 6: Agent Control Center (Multi-Agent Swarm Orchestrator)

#### Screen Purpose & User Journey
A live mission-control view of the 5-agent LangGraph workflow. Shows real-time agent execution status, state transfers, LLM token consumption, latency, and interactive step-through debugging.

#### Visual Wireframe
```text
+-----------------------------------------------------------------------------------------------------------------+
|  AGENT CONTROL CENTER — MULTI-AGENT SWARM ORCHESTRATION                                                         |
|  Inspect live LangGraph execution state, agent reasoning chains, and token budget consumption.                 |
+-----------------------------------------------------------------------------------------------------------------+
|  SELECT WORKFLOW EXECUTION: [ RUN_903d72c9 (CUST_00001) - 2026-11-29 09:40 UTC ▼ ]     Status: [ PAUSED (HR) ● ] |
+-----------------------------------------------------------------------------------------------------------------+
|                                                                                                                 |
|  LIVE LANGGRAPH WORKFLOW TOPOLOGY                                                                               |
|                                                                                                                 |
|   [ START ]                                                                                                     |
|       │                                                                                                         |
|       ▼                                                                                                         |
|   ┌────────────────────────┐      Status: COMPLETED (42ms)                                                      |
|   │ 1. DETECT AGENT        │ ──►  Signals: 6 behavioral degradation triggers identified                         |
|   └────────────────────────┘                                                                                    |
|       │                                                                                                         |
|       ▼                                                                                                         |
|   ┌────────────────────────┐      Status: COMPLETED (1.2s via LLM Gateway)                                      |
|   │ 2. DIAGNOSE AGENT      │ ──►  Hypothesis: "Service friction caused by billing errors + ticket deadlock"     |
|   └────────────────────────┘      Tokens: 342 prompt / 115 completion · Cost: $0.0009                           |
|       │                                                                                                         |
|       ▼                                                                                                         |
|   ┌────────────────────────┐      Status: COMPLETED (18ms)                                                      |
|   │ 3. PREDICT AGENT       │ ──►  Model: XGBoost v1.0.0 · Prob: 0.782 · Threshold: 0.38 · Flag: TRUE (HIGH RISK)|
|   └────────────────────────┘                                                                                    |
|       │                                                                                                         |
|       ▼                                                                                                         |
|   ┌────────────────────────┐      Status: COMPLETED (410ms)                                                     |
|   │ 4. STRATEGY AGENT      │ ──►  MCIA Optimizer: 3 ranked candidates proposed (Top: Exec Sponsor)             |
|   └────────────────────────┘                                                                                    |
|       │                                                                                                         |
|       ▼                                                                                                         |
|   ╔════════════════════════╗      ⚡ INTERRUPT ACTIVATED: PAUSED WAITING FOR HUMAN APPROVAL                     |
|   ║ ⚡ HUMAN APPROVAL      ║ ──►  State persisted in SQLite checkpointer `data/aura.db`                          |
|   ╚════════════════════════╝      Awaiting Reviewer: Owner / Admin / Approver                                    |
|       │                                                                                                         |
|       ▼ (Upon Approval)                                                                                         |
|   ┌────────────────────────┐      Status: PENDING RESUME                                                        |
|   │ 5. EXECUTE AGENT       │ ──►  Idempotent simulated action dispatch and audit log record                     |
|   └────────────────────────┘                                                                                    |
|       │                                                                                                         |
|       ▼                                                                                                         |
|    [ END ]                                                                                                      |
|                                                                                                                 |
+-----------------------------------------------------------------------------------------------------------------+
|  TOKEN BUDGET & GATEWAY TELEMETRY: Tenant Daily Budget: [ 32 / 50 calls used ]  ·  Total Spent Today: $0.038    |
+-----------------------------------------------------------------------------------------------------------------+
```

#### Component & Data Specifications
- **DAG Workflow Visualizer:** Vertical or horizontal directed acyclic graph with active pulsating glow on the current active/paused node.
- **Node Execution Inspector Drawer:** Clicking on any node opens a JSON viewer showing exact `input_json`, `output_json`, and execution duration.
- **Token Usage Meter:** Visual gauge showing daily LLM usage vs quota limit to prevent unexpected provider bills.
- **Backend Handlers:** `GET /api/agents/status`, `GET /api/agents/runs/{run_id}`, `GET /api/analysis/{run_id}`.

---

### Screen 7: Federated Learning (Privacy-Preserving Collaborative Training)

#### Screen Purpose & User Journey
The architectural command center for decentralized, multi-tenant model improvement. Allows organizations to participate in privacy-preserving federated rounds without exposing raw customer data outside their database.

#### Visual Wireframe
```text
+-----------------------------------------------------------------------------------------------------------------+
|  FEDERATED LEARNING — PRIVACY-PRESERVING COLLABORATIVE TRAINING                                                 |
|  Decentralized model training across isolated tenant silos using Differential Privacy & Federated Averaging.   |
+-----------------------------------------------------------------------------------------------------------------+
|  FEDERATION STATUS: [ ONLINE ● ]    Global Model: AURA-Fed-XGB-v2.4    Current Round: 14 / 20                  |
+-----------------------------------------------------------------------------------------------------------------+
|                                                                                                                 |
|  FEDERATED NETWORK PARTICIPATION                                  PRIVACY & DIFFERENTIAL PRIVACY BUDGET         |
|  +------------------------------------------------------------+  +--------------------------------------------+ |
|  | Tenant Node: Veritas Tech (Local Node)                     |  | Epsilon (ε) Budget:      [======----] 4.2/10.0 | |
|  | Node Status: Ready for Round 15 Gradient Aggregation       |  | Delta (δ) Target:        1e-5 (Cryptographic)  | |
|  | Local Records: 12,000 customers (Isolated in data/aura.db) |  | Privacy Guarantee:       Rényi DP Enforced  | |
|  | Raw Data Transferred Outside Node: ZERO BYTES (Strict)     |  | Gradient Clipping:       Norm ≤ 1.0         | |
|  +------------------------------------------------------------+  +--------------------------------------------+ |
|                                                                                                                 |
|  MODEL ACCURACY IMPROVEMENT (Local vs Federated Global Model)                                                   |
|  ROC-AUC Benchmark Comparison:                                                                                  |
|  • Local Model Alone (Trained only on Veritas data):        [==================------] 0.647 ROC-AUC            |
|  • Federated Global Model (Aggregated across 8 tenants):    [=====================---] 0.728 ROC-AUC (+8.1%)   |
|                                                                                                                 |
|  +------------------------------------------------------------------------------------------------------------+ |
|  | FEDERATED ROUND HISTORY & AGGREGATION AUDIT                                                                | |
|  | Round #  | Timestamp         | Participating Nodes | Aggregation Algorithm | Global F1-Score | Status      | |
|  | Round 14 | 2026-11-28 22:00  | 8 Tenant Silos      | FedAvg + DP-SGD       | 0.442 (+0.02)   | Success     | |
|  | Round 13 | 2026-11-27 22:00  | 7 Tenant Silos      | FedAvg + DP-SGD       | 0.422           | Success     | |
|  | Round 12 | 2026-11-26 22:00  | 8 Tenant Silos      | FedAvg + DP-SGD       | 0.418           | Success     | |
|  +------------------------------------------------------------------------------------------------------------+ |
|  [ Trigger Local Gradient Computation ] [ Synchronize Global Model Weights ]                                    |
+-----------------------------------------------------------------------------------------------------------------+
```

#### Component & Data Specifications
- **Federation Status Header:** Current round, global model version, node connection health.
- **Privacy Budget Meter:** Visual display of Differential Privacy parameters ($\epsilon$ spent vs budget, $\delta$ failure probability) guaranteeing zero raw data leakage.
- **Performance Delta Graph:** Side-by-side bar comparing the local standalone model against the collaborative federated model.
- **Aggregation Ledger:** Audit table showing completed federation rounds and accuracy improvements.
- **Target Architecture:** Built using Flower (`flwr`) framework running local worker processes against central aggregator.

---

### Screen 8: Reports & Exports (Model Comparisons & Tenant Analytics)

#### Screen Purpose & User Journey
Allows analysts and compliance officers to generate, view, and download executive reports, machine learning comparison tables, and tenant retention activity summaries in CSV and PDF formats.

#### Visual Wireframe
```text
+-----------------------------------------------------------------------------------------------------------------+
|  REPORTS & AUDIT EXPORTS PORTAL                                                                                 |
|  Generate certified model validation reports, compliance documentation, and tenant activity summaries.          |
+-----------------------------------------------------------------------------------------------------------------+
|  AVAILABLE EXPORT PACKAGES                                                                                      |
|                                                                                                                 |
|  +--------------------------------------------+  +--------------------------------------------+                 |
|  | 📄 TENANT ACTIVITY REPORT (PDF)            |  | 📊 ML MODEL COMPARISON REPORT (CSV)        |                 |
|  | Comprehensive executive PDF containing:    |  | Full cross-validation metrics across:      |                 |
|  | • 30-Day Churn Risk Breakdown              |  | • Logistic Regression                      |                 |
|  | • Intervention Approvals & Denials         |  | • Random Forest Classifier                 |                 |
|  | • Simulated Actions & Outcomes Log         |  | • XGBoost Classifier (Trained & Tuned)     |                 |
|  | • Tenant MCIA Governance Weights           |  | Includes Accuracy, Precision, Recall, F1.  |                 |
|  |                                            |  |                                            |                 |
|  | [  Download Official Activity PDF  ↓  ]    |  | [  Download Model Comparison CSV  ↓  ]     |                 |
|  +--------------------------------------------+  +--------------------------------------------+                 |
|                                                                                                                 |
|  +--------------------------------------------+  +--------------------------------------------+                 |
|  | 📋 TENANT RECOMMENDATIONS (CSV)            |  | 🎯 THRESHOLD SENSITIVITY REPORT (CSV)      |                 |
|  | Raw export of all generated proposals:     |  | Out-of-fold threshold grid search:         |                 |
|  | • Action ID & Descriptive Title            |  | • Threshold values from 0.05 to 0.95       |                 |
|  | • Individual M, T, R, F utility components |  | • Precision, Recall, F1 curves             |                 |
|  | • Approval Status & Reviewer Timestamp     |  | • Capacity utilization percentages         |                 |
|  |                                            |  |                                            |                 |
|  | [  Download Recommendations CSV  ↓  ]      |  | [  Download Threshold Analysis CSV  ↓  ]   |                 |
|  +--------------------------------------------+  +--------------------------------------------+                 |
+-----------------------------------------------------------------------------------------------------------------+
|  LIVE MODEL DIAGNOSTICS (XGBoost Test Split @ 0.38 Threshold)                                                   |
|  Accuracy: 71.1% | Precision: 49.2% | Recall: 31.6% | F1-Score: 0.385 | Specificity: 86.7% | Brier: 0.195        |
+-----------------------------------------------------------------------------------------------------------------+
```

#### Component & Data Specifications
- **Report Cards:** Clean, card-based layout featuring one-click direct download buttons.
- **Dynamic PDF Generator:** Uses backend `reportlab` service to generate multi-page PDF documents on the fly with corporate header, timestamp, and audit watermark.
- **Embedded Metrics Summary:** Quick readout of certified test metrics so users don't have to open external spreadsheets for high-level numbers.
- **Backend Handlers:** `GET /api/reports/tenant.pdf`, `GET /api/reports/models`, `GET /api/reports/threshold`.

---

### Screen 9: Settings & Governance (Tenant, MCIA & LLM Configuration)

#### Screen Purpose & User Journey
Administrative console for Organization Owners and Admins to manage company settings, calibrate MCIA decision weights, configure LLM Gateway credentials, and manage team member access.

#### Visual Wireframe
```text
+-----------------------------------------------------------------------------------------------------------------+
|  SETTINGS & GOVERNANCE CONSOLE                                                                                  |
|  Manage organization profile, team members, decision weights, and LLM Gateway configurations.                   |
+-----------------------------------------------------------------------------------------------------------------+
|  [ 🏢 Organization ]  [ ⚖ MCIA Weights ]  [ 🤖 LLM Gateway ]  [ 👥 Team Members ]  [ 🔐 API & Security ]         |
+-----------------------------------------------------------------------------------------------------------------+
|                                                                                                                 |
|  TAB 2: MCIA MULTI-CRITERIA DECISION WEIGHTS CALIBRATION                                                        |
|  Adjust the operational trade-offs used by the Strategy Agent to score candidate retention actions.              |
|  Constraint: Sum of all weights must equal exactly 100% (1.00).                                                 |
|                                                                                                                 |
|  Money Weight (Cost Protection):         [ 25% ]  ━━━━━━━━●━━━━━━━━━━━━━━━━━━━━━━━                              |
|  Time Weight (Speed of Action):          [ 25% ]  ━━━━━━━━●━━━━━━━━━━━━━━━━━━━━━━━                              |
|  Relationship Weight (Brand Loyalty):    [ 25% ]  ━━━━━━━━●━━━━━━━━━━━━━━━━━━━━━━━                              |
|  Feasibility Weight (Ease of Execution): [ 25% ]  ━━━━━━━━●━━━━━━━━━━━━━━━━━━━━━━━                              |
|                                                                                                                 |
|  Total Weight Sum: 100% [ Valid ● ]                           [  Save MCIA Configuration  ]                     |
|                                                                                                                 |
|  -------------------------------------------------------------------------------------------------------------  |
|                                                                                                                 |
|  TAB 3: CENTRAL LLM GATEWAY SETTINGS                                                                            |
|  Optional generative enhancement for the Diagnose and Strategy agents. Deterministic fallback enabled.         |
|                                                                                                                 |
|  [✓] Enable LLM Integration for Root Cause Diagnosis                                                           |
|  LLM Provider: [ Anthropic Claude / OpenAI / Gemini ▼ ]    Model: [ claude-3-5-sonnet-20241022               ] |
|  Daily Tenant Call Quota: [ 50 calls / day            ]    Timeout: [ 20 seconds                             ] |
|  Backend API Key: [ **************************************************** ]  [ Test Provider Connection ]        |
|                                                                                                                 |
|  [!] Privacy Notice: Customer IDs and raw PII are automatically scrubbed before prompt generation.              |
|                                                               [  Save Gateway Settings  ]                       |
+-----------------------------------------------------------------------------------------------------------------+
```

#### Component & Data Specifications
- **Navigation Tabs:**
  - `Organization Profile`: Edit company name, industry, tenant ID, database connection info.
  - `MCIA Weights`: 4 synchronized sliders that validate $\sum w_i = 1.0$.
  - `LLM Gateway`: Provider selector, model string, daily call limiter, status indicator (`Active`, `Quota Reached`, `Fallback Active`).
  - `Team Members`: Table of users with roles (`Owner`, `Admin`, `Approver`, `Viewer`) and an "Invite Member" modal.
- **Backend Handlers:** `GET /api/settings`, `PUT /api/settings/mcia`, `GET /api/settings/llm`, `PUT /api/settings/llm`, `GET /api/tenant/users`, `POST /api/tenant/users`.

---

## 6. Implementation Roadmap & Execution Steps

To translate this specification into the codebase, execute the following phased roadmap:

```mermaid
flowchart LR
    Phase1["Phase 1: Design System & CSS Overhaul"]
    Phase2["Phase 2: Screen Wireframe Refactoring"]
    Phase3["Phase 3: Interactive Visualizations"]
    Phase4["Phase 4: Federated Learning Integration"]

    Phase1 --> Phase2 --> Phase3 --> Phase4
```

1. **Phase 1: Design System & CSS Overhaul (Immediate)**
   - Enhance `frontend/components.py` with custom CSS for cards (`.aura-card`), badge pills (`.aura-badge-high`, `.aura-badge-critical`), and modern tabular styling.
   - Inject Google Font `Inter` and `JetBrains Mono` into Streamlit app headers.

2. **Phase 2: Screen-by-Screen UI Refactoring**
   - Refactor `login_view()` in `frontend/app.py` to match the split-screen Landing Wireframe (Screen 0).
   - Upgrade `overview_page()` to the Executive Dashboard (Screen 1) with KPI ribbon and capacity progress bar.
   - Refactor `customers_page()` (Screen 2) with multi-attribute filtering and sticky headers.
   - Update `history_page()` (Screen 3) into a timeline ledger with outcome recording modal.
   - Refactor `actions_page()` (Screen 5) into high-impact recommendation cards with MCIA radar charts.

3. **Phase 3: Agent Control Center & Interactive Visualizations**
   - Add a dedicated `Agent Control Center` page to `frontend/app.py` displaying the live LangGraph topology and token telemetry.
   - Enhance `Causal Explorer` using Cytoscape.js or custom Plotly node styling with chronological waterfall.

4. **Phase 4: Federated Learning Module Implementation**
   - Create `backend/federated/` module implementing Flower (`flwr`) client and server.
   - Add the Federated Learning screen (Screen 7) with differential privacy budget tracking and local vs global model benchmarking.

---

*This document is saved in the workspace at `docs/AURA_PROGRESS_AND_UI_SPECIFICATION.md` and registered in your Brain artifact directory for immediate download and sharing.*

