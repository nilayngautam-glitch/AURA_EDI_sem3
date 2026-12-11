# AURA — Project Context and Development Handover

## 1. Project Overview

**Project Name:** AURA

**Full Form:** AI-Powered User Retention Analytics

**Project Type:** Academic engineering project and practical software engineering prototype.

**Domains:**

- Artificial Intelligence
- Machine Learning
- Customer Analytics
- Event-Driven Architecture
- Distributed Event Processing
- Multi-Agent Systems
- Decision Intelligence

AURA is an AI-powered customer retention decision-support platform designed to identify customers at risk of churn, analyze their behavioural signals, predict churn probability, recommend suitable retention interventions, and execute approved actions in a controlled and auditable manner.

AURA is not intended to be merely a churn prediction dashboard. Its primary objective is to integrate the complete customer retention decision lifecycle into a unified platform.

The project must be technically sound, reproducible, explainable, modular, and suitable for academic demonstration and technical interviews.

---

## 2. Instructions for the Development Agent

You are responsible for continuing the development of an existing project, not creating a new project from scratch.

The repository contains the implementation developed so far.

The following files provide project context:

- `PROJECT_CONTEXT.md`: Overall project context and requirements.
- `PROJECT_REPORT.pdf`: Final target architecture and academic project requirements.
- `AGENTS.md`: Persistent development instructions.
- `PROGRESS.md`: Actual development progress.
- `IMPLEMENTATION_PLAN.md`: Development roadmap.
- `README.md`: Application setup and execution instructions.
- `docs/`: Additional technical documentation.

### Sources of Truth

The existing source code and verified runtime behaviour represent the current implementation.

The project report represents the intended final system. A feature appearing in the report does not mean that it has already been implemented.

Before implementing any new feature:

1. Inspect the relevant source code.
2. Understand the existing architecture.
3. Check existing dependencies and tests.
4. Identify what is already implemented.
5. Identify missing or broken functionality.
6. Propose a technically justified implementation.
7. Preserve existing working functionality.
8. Test the implementation.
9. Update relevant documentation and progress tracking.

Do not unnecessarily repeat the entire repository audit for every small task.

---

## 3. Strict Zero-Cost Development Policy

The entire project must be developed with zero additional financial expenditure.

Mandatory constraints:

- Do not introduce paid APIs.
- Do not require paid cloud infrastructure.
- Do not require paid subscriptions.
- Do not introduce metered services.
- Do not require external LLM API credits.
- Do not provision AWS, Azure, or Google Cloud resources that could incur charges.
- Do not purchase additional Codex credits.
- Prefer free, open-source, and locally hosted technologies.
- Use the existing development computer for development and demonstration.
- Ensure the entire core application works without external API keys.
- Keep generative AI integration optional.
- Use deterministic explanations or local Ollama models when appropriate.
- Prioritize efficient implementation and reasonable hardware requirements.

The application must remain functional without an external LLM.

---

## 4. Problem Statement

Traditional customer retention systems often depend on static customer records, periodic reports, and isolated churn prediction models.

Such systems may lack:

- Continuous behavioural event monitoring.
- Early identification of customer disengagement.
- Evidence-based customer diagnostics.
- Personalized retention recommendations.
- Cost-aware intervention selection.
- Human oversight.
- Decision traceability.
- Reliable event processing.

AURA addresses these limitations by integrating event processing, machine learning, graph analytics, multi-agent orchestration, decision optimization, and human-governed execution.

---

## 5. Final Project Objectives

The completed application should:

1. Generate reproducible synthetic customer behavioural events.
2. Process customer events through Apache Kafka.
3. Validate incoming events and reject invalid records.
4. Prevent duplicate event processing.
5. Maintain a durable customer event ledger.
6. Update customer features from incoming events.
7. Trigger customer analysis based on relevant behavioural changes.
8. Identify customer risk indicators.
9. Predict customer churn probability using machine learning.
10. Generate evidence-backed diagnostic explanations.
11. Rank suitable customer retention interventions.
12. Apply business policies and operational constraints.
13. Require explicit human approval before execution.
14. Prevent unauthorized or duplicate execution.
15. Maintain complete workflow and audit history.
16. Provide an interactive operator dashboard.
17. Support reproducible testing and local deployment.

---

## 6. Target System Architecture

The intended event-driven workflow is:

```text
Customer Behavioural Data
          |
          v
Python NHPP Event Simulator
          |
          v
Kafka Producer
          |
          v
aura.events.raw
          |
          v
Kafka Consumer
          |
          v
Schema and Tenant Validation
          |
          +------> Invalid Events --> Dead-Letter Queue
          |
          v
Deterministic Event Identification
          |
          v
Database Transaction
    |-- Event Ledger
    |-- Customer Feature Updates
    |-- Transactional Outbox
          |
          v
Outbox Relay
          |
          v
aura.events.validated
          |
          v
Event-Triggered Analysis
          |
          v
LangGraph Workflow
          |
          v
DetectAgent
          |
          v
DiagnoseAgent
          |
          v
PredictAgent
          |
          v
StrategyAgent + MCIA
          |
          v
Human Approval
     |          |
 Approved     Rejected
     |          |
     v          v
ExecuteAgent   Record Rejection
     |
     v
Simulated Retention Action
     |
     v
Database, Feedback and Audit Logs
```

Supporting components:

- Streamlit operator frontend.
- FastAPI backend.
- SQLAlchemy ORM.
- SQLite or PostgreSQL database.
- Alembic migrations.
- NetworkX graph engine.
- Saved machine-learning artifacts.
- Optional LLM gateway.
- Automated tests.
- Docker-based local deployment.

Prediction, diagnosis, strategy recommendation, authorization, and execution must remain separate responsibilities.

---

## 7. Technology Stack

### Programming

- Python

### Frontend

- Streamlit
- Plotly
- Custom CSS
- Interactive dashboards

### Backend

- FastAPI
- Pydantic
- Uvicorn
- REST APIs
- Authenticated WebSocket support

### Machine Learning

- Scikit-learn
- XGBoost
- Pandas
- NumPy
- Joblib
- SHAP, if justified for future explainability

### Agent Orchestration

- LangGraph
- Structured workflow state
- Persistent checkpoints
- Human-in-the-loop interrupts

### Event Processing

- Apache Kafka
- Kafka producers and consumers
- Nonhomogeneous Poisson process event simulation
- Deterministic UUIDv5 event identifiers
- Dead-letter queue
- Transactional outbox pattern

### Graph Analytics

- NetworkX

### Database

- SQLite for local development
- SQLAlchemy ORM
- Alembic migrations
- PostgreSQL for optional advanced local deployment

### Authentication and Security

- Password hashing
- JWT authentication
- Role-based access control
- Tenant isolation

### Testing and Deployment

- Pytest
- Git
- Docker
- Docker Compose

### Optional Generative AI

- OpenAI-compatible LLM gateway
- Local Ollama models
- Structured response validation
- Deterministic fallback explanations

Do not introduce unnecessary technologies simply to increase the apparent complexity of the project.

---

## 8. Existing Project Status

The project already contains a substantial application implementation.

Previous inspections identified the following components in the source code:

### Application Foundation

- Modular Python application.
- FastAPI backend.
- Streamlit frontend.
- SQLAlchemy persistence.
- Alembic migration framework.
- Docker configuration.
- Existing project documentation.

### Machine Learning

- Synthetic customer dataset.
- Data preprocessing pipeline.
- Feature schema validation.
- Logistic Regression.
- Random Forest.
- XGBoost.
- Hyperparameter tuning.
- Stratified cross-validation.
- Model comparison.
- Saved model artifacts.
- Inference pipeline.
- Capacity-constrained threshold optimization.
- Model evaluation reports.
- Feature importance reporting.

### Agent System

- DetectAgent.
- DiagnoseAgent.
- PredictAgent.
- StrategyAgent.
- ExecuteAgent.
- LangGraph orchestration.
- Workflow state management.
- Persistent checkpoints.
- Human approval and rejection.

### Customer Analysis

- Seeded local event simulator.
- Behavioural risk indicators.
- Rule-based detection.
- Diagnostic explanations.
- NetworkX customer-event graphs.

### Retention Decision Support

- Retention action library.
- MCIA weighted action ranking.
- Customer eligibility checks.
- Recommendation persistence.
- Approval and rejection.
- Simulated action execution.
- Duplicate execution prevention.
- Audit records.
- Outcome feedback.

### Application Services

- User authentication.
- Role-based authorization.
- Tenant-scoped data access.
- Customer search and filtering.
- Pagination.
- Dataset validation and import.
- CSV exports.
- PDF activity reports.
- Optional LLM integration.
- Deterministic LLM fallback.

### Testing

- Existing automated Pytest suite.
- Historical documentation of 29 passing tests.
- Historical browser review of ten workspace pages.

These are source-presence findings and historical results.

Do not consider them runtime-verified until the current environment and application have been tested.

---

## 9. Known Implementation Gaps

Previous inspection identified the following discrepancies between the existing codebase and the final report:

- Apache Kafka infrastructure is absent from the previously inspected application.
- The existing simulator generates bounded synthetic events rather than a complete NHPP event stream.
- Kafka producers and consumers are missing.
- Raw, validated, and dead-letter topics are missing.
- Durable Kafka event ingestion is missing.
- Deterministic UUIDv5 event deduplication is not established.
- Transactional outbox infrastructure is missing.
- Streaming feature aggregation is missing.
- Event-triggered LangGraph analysis is missing.
- MCIA uses an earlier formulation with equal default weights.
- MCIA utility scores are largely based on static action ratings.
- PostgreSQL deployment remains unverified.
- Complete runtime and browser verification remains pending.

Reconfirm these findings against the actual repository before implementation.

Do not duplicate functionality that may already have been added.

---

## 10. Machine-Learning Architecture

AURA uses supervised binary classification for customer churn prediction.

### Target Variable

- 0: Non-churn.
- 1: Churn.

### Dataset

The existing dataset is synthetic.

Reported dataset characteristics:

- Total customers: 12,000.
- Model input features: 34.
- Churn customers: 3,485.
- Non-churn customers: 8,515.
- Churn proportion: approximately 29.04%.
- Training samples: 9,600.
- Testing samples: 2,400.
- Stratified train-test split: 80:20.

Features include:

- Customer tenure.
- Subscription details.
- Billing information.
- Product usage.
- Customer activity.
- Support interactions.
- Satisfaction indicators.
- Service-related metrics.

Customer identifiers must not be included as model input features.

### Preprocessing

- Numerical median imputation.
- Numerical standardization.
- Categorical most-frequent imputation.
- One-hot encoding.
- Saved preprocessing pipeline.
- Feature schema validation.

### Models Evaluated

1. Logistic Regression.
2. Random Forest.
3. XGBoost.

### Model Selection

Three-fold stratified cross-validation is performed on training data.

The model selection criterion is mean cross-validation ROC-AUC.

The selected model is XGBoost.

Reported model version: `churn-v1`.

Reported training cross-validation ROC-AUC: 0.6278.

Always verify final hyperparameters and dependencies using the actual saved model metadata.

### Existing Held-Out Test Results

At classification threshold 0.50:

| Metric | Logistic Regression | Random Forest | XGBoost |
|---|---:|---:|---:|
| Accuracy | 0.5863 | 0.7046 | 0.7108 |
| Precision | 0.3647 | 0.4709 | 0.5108 |
| Recall | 0.5725 | 0.1392 | 0.1019 |
| F1-score | 0.4456 | 0.2148 | 0.1699 |
| ROC-AUC | 0.6206 | 0.6279 | 0.6475 |
| PR-AUC | 0.4053 | 0.3953 | 0.4181 |

Although Logistic Regression achieves a higher F1-score at the default threshold, XGBoost was selected using training cross-validation ROC-AUC.

### Operational Threshold Optimization

The business may have limited capacity to contact at-risk customers.

AURA selects a classification threshold using training-only out-of-fold predictions to maximize F1-score while restricting the flagged population to a maximum of 20% on the threshold-selection data.

Selected threshold: 0.38.

Reported held-out results:

| Metric | Value |
|---|---:|
| Accuracy | 70.67% |
| Precision | 49.22% |
| Recall | 31.56% |
| F1-score | 38.46% |
| Specificity | 86.67% |
| Flagged population | 18.63% |
| ROC-AUC | 0.6475 |
| PR-AUC | 0.4181 |

The existing model's predictive performance is modest.

Do not claim that approximately 71% accuracy alone establishes strong predictive performance.

Threshold optimization is not probability calibration.

### Future ML Improvements

- Exploratory data analysis.
- Feature engineering.
- Class imbalance investigation.
- Feature leakage investigation.
- Model comparison under equivalent outreach constraints.
- Probability calibration.
- Brier score analysis.
- SHAP feature attribution.
- Subgroup performance evaluation.
- Reproducible retraining.
- Model version management.
- Temporal validation where suitable.
- Real-world evaluation if authorized data becomes available.

Do not introduce deep learning without a measurable technical justification.

Do not retrain or replace existing saved models without explicit approval.

---

## 11. Multi-Agent Architecture

AURA uses five specialized application agents coordinated through LangGraph.

These agents are not required to be independent LLMs.

### Agent 1: DetectAgent

Responsibilities:

- Examine customer features.
- Examine customer event history.
- Detect behavioural risk indicators.
- Identify declining product engagement.
- Identify inactivity.
- Detect payment failures.
- Detect repeated or unresolved support tickets.
- Detect service problems.
- Produce structured evidence.

Example indicators:

- `payment_failures_90d`
- `support_tickets_30d`
- `unresolved_tickets`
- `last_activity_days`
- `login_frequency_30d`
- `service_downtime_hours`
- `satisfaction_score`

### Agent 2: DiagnoseAgent

Responsibilities:

- Interpret detected signals.
- Group evidence into diagnostic categories.
- Generate possible explanations for customer disengagement.
- Provide evidence-backed diagnostic summaries.
- Optionally use an LLM.
- Provide deterministic fallback explanations.

Diagnostic explanations must not be presented as proof of causation.

### Agent 3: PredictAgent

Responsibilities:

- Load the saved churn prediction model.
- Validate the required feature schema.
- Run inference.
- Generate estimated churn probability.
- Apply the operational classification threshold.
- Assign risk classifications.
- Record model version and prediction metadata.

### Agent 4: StrategyAgent

Responsibilities:

- Identify eligible retention interventions.
- Apply customer suitability rules.
- Apply business policies.
- Rank interventions using MCIA.
- Provide recommendation rationales.
- Persist recommendations.
- Submit recommendations for human review.

### Agent 5: ExecuteAgent

Responsibilities:

- Verify recommendation approval.
- Verify reviewer authorization.
- Verify tenant ownership.
- Verify customer ownership.
- Prevent duplicate execution.
- Record simulated retention actions.
- Generate audit records.

ExecuteAgent must never execute an unapproved recommendation.

### Workflow

```text
Detect
  -> Diagnose
  -> Predict
  -> Strategy
  -> Human Approval
  -> Execute
```

A rejected recommendation must terminate the corresponding execution path.

Workflow state and approval history must remain durable and auditable.

---

## 12. MCIA Optimizer

MCIA stands for Multi-Criteria Intervention Allocation.

MCIA is a heuristic weighted decision-support algorithm, not a trained machine-learning model.

Its purpose is to rank eligible retention interventions for individual customers.

### Target Scoring Criteria

- R: Retention-benefit proxy.
- F: Customer segment fit.
- M: Monetary cost.
- T: Operational turnaround time.

All criteria must be normalized consistently before scoring.

### Target Utility Formula

```text
U = wR * R + wF * F - wM * M - wT * T
```

### Default Weights

| Criterion | Weight |
|---|---:|
| Retention benefit | 0.40 |
| Segment fit | 0.25 |
| Monetary cost | 0.20 |
| Turnaround time | 0.15 |
| Total | 1.00 |

Higher retention-benefit and segment-fit scores should improve utility.

Higher monetary costs and turnaround times should reduce utility.

### Earlier Implementation

The previous optimizer used static ratings on a 1–5 scale and equal default weights of 0.25.

The earlier criteria were money, time, relation, and feasibility.

The existing scoring semantics must be inspected before migrating to the target formulation.

Do not silently reinterpret existing criterion values.

### Retention Action Library

- Billing assistance.
- Priority technical support.
- Product onboarding.
- Customer-success follow-up.
- Retention discounts.
- Contract review.

### Business Constraints

- Customer suitability.
- Action eligibility.
- Tenant policies.
- Budget limitations.
- Action cooldowns.
- Renewal conditions.
- Human approval.

### Future Improvements

- Customer-specific criterion scores.
- Transparent criterion-level utility breakdowns.
- MCIA weight sensitivity analysis.
- Improved eligibility rules.
- Campaign-level budget allocation where justified.
- Outcome feedback integration.

MCIA utility is not a calibrated retention probability or a proven treatment effect.

Do not claim that MCIA has reduced churn without corresponding outcome evidence.

---

## 13. NetworkX Graph Analytics

NetworkX is used to construct descriptive customer-event-indicator graphs.

### Node Types

- Customer nodes.
- Event nodes.
- Risk indicator nodes.

### Example Relationships

```text
Customer
  -> Payment Failure Event
  -> Billing Risk Indicator

Customer
  -> Support Ticket Event
  -> Support Risk Indicator

Customer
  -> Login Event
  -> Engagement Indicator
```

The graph helps operators explore relationships between customer behaviour and risk indicators.

Important distinctions:

- NetworkX is not a Graph Neural Network.
- AURA does not currently train a GNN.
- The graph is descriptive, not causal.
- Graph edges do not establish cause-and-effect relationships.

The frontend page may retain the historical name Causal Explorer, but its functionality must be accurately described.

---

## 14. Behavioural Event Simulation

### Existing Implementation

The earlier implementation contains a seeded local event simulator in:

`backend/services/event_simulator.py`

It generates synthetic events using aggregate customer features.

Example events:

- Payment failures.
- Support tickets.
- API errors.
- Login events.

This implementation is not a complete Kafka event-processing pipeline.

### Target Implementation

Implement a reproducible behavioural event simulator using a nonhomogeneous Poisson process (NHPP).

NHPP allows event arrival rates to vary over time.

Reported target configuration:

- Customers: 12,000.
- Observation period: 30 days.
- Simulated hours: 720.
- Approximately 18–45 events per account.
- Random seed: 42.
- Approximate workload: 216,000–540,000 events.

These values are target simulation parameters, not independently verified benchmark results.

The simulator should:

- Generate realistic synthetic event types.
- Support changing event intensities.
- Produce reproducible results.
- Generate valid timestamps.
- Produce deterministic event identities.
- Support configurable customer counts and simulation duration.
- Publish events to Kafka.
- Support small development workloads for local testing.
- Avoid excessive memory consumption.

Start with small workloads during development and scale only after correctness is verified.

---

## 15. Apache Kafka Architecture

Kafka is a major remaining requirement in the previously inspected implementation.

### Required Topics

```text
aura.events.raw
aura.events.validated
aura.events.dlq
```

### Partition Key

```text
tenant_id:customer_id
```

Customer-level partitioning should preserve event ordering within a Kafka partition.

### Event Lifecycle

```text
Event Simulator
  -> Kafka Producer
  -> Raw Topic
  -> Kafka Consumer
  -> Schema Validation
  -> Tenant Validation
  -> Deterministic UUIDv5 Identification
  -> Deduplication
  -> Database Transaction
  -> Event Ledger
  -> Customer Feature Updates
  -> Transactional Outbox
  -> Outbox Relay
  -> Validated Topic
  -> Downstream Analysis
```

Invalid or unauthorized events should be routed to the dead-letter queue with appropriate diagnostic information.

### Event Validation

Validate:

- Event schema.
- Required identifiers.
- Tenant ownership.
- Customer ownership.
- Event type.
- Timestamp.
- Event payload.
- Deterministic event identity.

The exact schema should be designed after inspecting the existing customer and event database models.

### Reliability Requirements

- At-least-once event delivery.
- Idempotent event processing.
- Duplicate suppression.
- Database uniqueness constraints.
- Durable event persistence.
- Transactional customer feature updates.
- Transactional outbox persistence.
- Offset commits after successful durable processing.
- Retry handling.
- Consumer restart recovery.
- Downstream deduplication.
- Tenant isolation.

Do not claim exactly-once processing merely because Kafka producer idempotence is enabled.

### Transactional Outbox

The following operations should occur within the same database transaction:

1. Insert a newly accepted event into the event ledger.
2. Update relevant customer features.
3. Create an outbox record.

A separate relay publishes pending outbox records to the validated Kafka topic.

Publication failures must be retryable.

Downstream consumers must tolerate repeated publication.

### Event-Triggered Analysis

Relevant validated events should trigger or schedule analysis using the existing LangGraph workflow.

Do not automatically trigger a complete analysis for every incoming event without considering system load.

Use a justified mechanism for:

- Relevant event filtering.
- Analysis scheduling.
- Duplicate analysis prevention.
- Cooldowns or batching where appropriate.
- Handling updated customer state.
- Maintaining workflow consistency.

Event-triggered analysis must not bypass human approval.

---

## 16. Frontend Architecture

The Streamlit application contains ten main workspace pages.

### 1. Overview

- Customer count.
- Customer risk distribution.
- Dashboard statistics.
- Recent activity.
- Recommendations.
- Workflow status.

### 2. Customers

- Customer list.
- Search.
- Filters.
- Sorting.
- Pagination.

### 3. Customer Profile

- Customer features.
- Customer event history.
- Churn prediction.
- Analysis workflow.
- Risk indicators.
- Recommendations.

### 4. Model Report

- Model comparison.
- Evaluation metrics.
- Confusion matrices.
- Feature importance.
- Classification threshold.
- Model metadata.

### 5. Causal Explorer

- NetworkX graph visualization.
- Customer-event relationships.
- Risk indicator exploration.
- Graph filtering.

### 6. Retention Center

- Ranked recommendations.
- MCIA utility.
- Recommendation details.
- Human approval.
- Human rejection.
- Simulated execution status.

### 7. History and Activity

- Analysis history.
- Agent executions.
- Approval history.
- Execution history.
- Audit records.
- Outcome feedback.

### 8. Datasets

- CSV upload.
- Schema validation.
- Dataset preview.
- Dataset import.
- Dataset version tracking.

Dataset upload must not automatically retrain the active model.

### 9. Reports

- CSV exports.
- PDF activity reports.
- Operational summaries.

### 10. Settings

- Tenant settings.
- User management.
- Role management.
- MCIA weights.
- Optional LLM configuration.

### Future Frontend Improvements

- Event monitoring.
- Kafka pipeline health.
- Customer event timelines.
- Live or near-real-time workflow updates.
- Better recommendation explanations.
- Improved graph rendering.
- Consistent typography and spacing.
- Improved loading and error states.
- Improved navigation and accessibility.

Preserve the existing frontend unless there is a clear technical reason to modify it.

Do not rebuild the entire frontend unnecessarily.

---

## 17. Backend Architecture

FastAPI handles:

- Authentication.
- Session management.
- Tenant isolation.
- Role-based authorization.
- Customer management.
- Dataset management.
- Machine-learning inference.
- Agent workflow execution.
- Recommendation generation.
- Approval and rejection.
- Simulated execution.
- Audit history.
- Feedback.
- Reports.

The earlier implementation contains REST APIs and an authenticated WebSocket endpoint.

The Streamlit frontend primarily uses HTTP requests and refresh or polling mechanisms.

Inspect actual API routes before modifying frontend integrations.

Preserve existing API contracts where possible.

New event-processing services should be integrated into the existing application architecture rather than implemented as an unrelated second application.

---

## 18. Database Architecture

The application uses SQLAlchemy ORM.

SQLite is the default local development database.

Alembic manages schema migrations.

PostgreSQL is optional and should not introduce mandatory infrastructure costs.

### Existing Major Database Entities

- `tenants`
- `users`
- `memberships`
- `dataset_versions`
- `customers`
- `customer_events`
- `model_metadata`
- `predictions`
- `analysis_runs`
- `agent_executions`
- `recommendations`
- `approvals`
- `action_executions`
- `outcome_feedback`
- `audit_logs`
- `llm_usage`

### Additional Requirements

The event-driven architecture requires appropriate persistence for:

- Event ledger.
- Deterministic event identity.
- Event processing status.
- Transactional outbox.
- Outbox publication status.
- Downstream processing deduplication where required.

Inspect existing database models before adding new tables.

Reuse suitable structures instead of creating redundant tables.

### Database Rules

- Preserve existing relationships.
- Preserve tenant isolation.
- Preserve approval history.
- Preserve audit records.
- Use Alembic migrations.
- Avoid destructive schema changes.
- Do not reset or delete existing databases without permission.
- Use isolated databases for automated tests.

---

## 19. Security and Governance

The system must maintain:

- Password hashing.
- Bearer-token authentication.
- Role-based access control.
- Tenant-scoped queries.
- Reviewer authorization.
- Human approval.
- Audit logging.
- Idempotent execution.
- Structured input validation.
- Sensitive data protection.
- LLM data minimization.

### Existing User Roles

- Owner.
- Admin.
- Analyst.
- Approver.

### Mandatory Governance Rules

- LLMs cannot authorize retention actions.
- LLMs cannot execute retention actions.
- Prediction scores cannot directly authorize execution.
- Strategy recommendations cannot directly authorize execution.
- Rejected recommendations must never execute.
- Every execution must be associated with a valid approval.
- Duplicate execution must be prevented.
- Cross-tenant data access must be prevented.
- Unauthorized users must not approve or execute interventions.

### Repository Security

Never expose or commit:

- API keys.
- Passwords.
- Authentication tokens.
- Personal information.
- Sensitive `.env` files.
- Unnecessary databases.
- Virtual environments.
- Runtime caches.
- Private credentials.

Inspect `.gitignore` and existing Git tracking before committing.

Do not automatically remove tracked files or Git history without permission.

---

## 20. Optional LLM Integration

The optional LLM gateway may improve:

- Diagnostic explanations.
- Recommendation rationales.
- Human-readable summaries.

It must not replace:

- XGBoost prediction.
- MCIA ranking.
- Deterministic business rules.
- Human authorization.
- ExecuteAgent safeguards.

Requirements:

- Optional provider configuration.
- Structured response validation.
- Minimal evidence sent to external providers.
- Tenant-level enablement.
- Usage limits.
- Graceful handling of failures.
- Deterministic fallback.
- No automatic execution authority.

The preferred zero-cost implementation is deterministic explanations.

Local Ollama integration may be explored if available hardware can support it.

No paid API must be required.

---

## 21. Important Project Limitations

AURA is an academic engineering prototype.

The project uses synthetic customer data.

The final execution mechanism is simulated and auditable.

The application does not currently establish:

- Real commercial customer retention performance.
- Actual churn reduction.
- Actual retention uplift.
- Actual revenue improvement.
- Real return on investment.
- Validated causal treatment effects.
- Production-certified security.
- Production-scale reliability.
- Live CRM integration.
- Live email or SMS execution.
- Live billing-system modifications.

Do not make unsupported claims about these capabilities.

Kafka throughput, processing latency, and scalability metrics must only be reported after actual benchmarking.

Do not fabricate experimental results.

---

## 22. Development Roadmap

### Phase 1: Codebase Audit and Stabilization

Establish a reliable development baseline.

Tasks:

- Inspect current repository structure.
- Inspect existing documentation.
- Verify Git status.
- Review repository hygiene.
- Verify Python compatibility.
- Establish a clean local environment.
- Verify dependencies.
- Verify saved model compatibility.
- Verify database migrations.
- Run existing tests.
- Start the backend.
- Start the frontend.
- Verify existing API integration.
- Verify the complete approval workflow.
- Resolve critical existing bugs.
- Update setup documentation.
- Update the progress tracker.

Acceptance criterion:

The existing application runs reproducibly, and the actual status of its components is documented.

### Phase 2: Kafka Foundation

Tasks:

- Select a compatible free Kafka client.
- Configure local Kafka infrastructure.
- Configure Docker Compose.
- Create raw, validated, and dead-letter topics.
- Design event schemas.
- Implement deterministic event identities.
- Implement the NHPP event simulator.
- Implement the Kafka producer.
- Add event generation and publication tests.

Acceptance criterion:

Reproducible synthetic customer events can be published successfully to the raw Kafka topic.

### Phase 3: Reliable Event Processing

Tasks:

- Implement the Kafka consumer.
- Implement schema validation.
- Implement tenant and customer validation.
- Implement dead-letter routing.
- Implement event ledger persistence.
- Implement database deduplication.
- Implement customer feature aggregation.
- Implement transactional outbox persistence.
- Implement the outbox relay.
- Implement retries and recovery.
- Verify offset commit behaviour.
- Test malformed and duplicate events.
- Test consumer restart recovery.

Acceptance criterion:

Valid events produce durable and idempotent customer state updates, while invalid events are safely rejected.

### Phase 4: End-to-End Agent Integration

Tasks:

- Connect validated events to the existing LangGraph workflow.
- Ensure updated features match the trained model schema.
- Implement relevant-event analysis triggers.
- Prevent unnecessary duplicate analysis.
- Verify prediction persistence.
- Verify updated diagnostic evidence.
- Verify recommendation generation.
- Verify human approval and rejection.
- Verify idempotent execution.
- Verify frontend visibility.
- Add end-to-end tests.

Acceptance criterion:

A customer event can flow through Kafka, persistence, analysis, recommendation, human approval, and simulated execution.

### Phase 5: MCIA Improvements

Tasks:

- Reconcile existing and target scoring formulations.
- Update default weights.
- Implement customer-specific benefit proxies.
- Implement customer-specific segment fit.
- Add transparent score breakdowns.
- Improve eligibility rules.
- Add justified cost and cooldown constraints.
- Evaluate weight sensitivity.
- Test recommendation ranking.

Acceptance criterion:

MCIA generates explainable, customer-specific rankings aligned with the final project requirements.

### Phase 6: Machine-Learning Improvements

Tasks:

- Analyze the existing dataset.
- Investigate modest ROC-AUC.
- Investigate feature leakage.
- Improve feature engineering.
- Evaluate models under equivalent operational constraints.
- Evaluate calibration.
- Review subgroup performance.
- Add explainability where justified.
- Establish reproducible retraining.
- Maintain model versions.

Acceptance criterion:

Machine-learning changes are supported by reproducible evaluation and measurable evidence.

Do not replace the existing model without a justified improvement or explicit approval.

### Phase 7: Frontend Improvements

Tasks:

- Audit all ten workspace pages.
- Add event monitoring.
- Add pipeline health information.
- Add event timelines.
- Improve graph usability.
- Improve recommendation explanations.
- Improve approval workflows.
- Improve loading and error states.
- Verify filters and pagination.
- Verify exports.
- Improve overall visual consistency.

Acceptance criterion:

The frontend accurately exposes the complete event-driven customer retention workflow.

### Phase 8: Final Testing and Deployment

Tasks:

- Complete unit and integration testing.
- Complete end-to-end testing.
- Test duplicate event processing.
- Test failure recovery.
- Test authorization and tenant isolation.
- Test concurrent processing.
- Benchmark event throughput.
- Benchmark event-processing latency.
- Verify Docker deployment.
- Verify PostgreSQL if included.
- Document local deployment.
- Document architecture and limitations.
- Align the final implementation and project report.

Acceptance criterion:

The completed project is reproducible, demonstrable, tested, and consistent with the final report.

---

## 23. Development Workflow

Complete one development task at a time.

For each task:

1. Read the relevant requirements.
2. Inspect relevant existing files.
3. Identify the minimum necessary modifications.
4. Explain the proposed implementation.
5. Implement the functionality.
6. Add or update tests.
7. Run relevant tests.
8. Investigate failures.
9. Review code changes.
10. Update documentation.
11. Update `PROGRESS.md`.
12. Identify the next logical task.

Do not automatically start unrelated development phases.

Do not rewrite large modules merely for stylistic reasons.

Do not silently introduce new architectural decisions.

Do not suppress test failures to make the application appear functional.

Prefer small, testable, reversible changes.

---

## 24. Testing Requirements

Testing must cover both successful and failure scenarios.

Important test categories:

- Model inference.
- Feature schema validation.
- Agent behaviour.
- MCIA calculations.
- Authentication.
- Authorization.
- Tenant isolation.
- Human approval.
- Human rejection.
- Duplicate execution.
- Event validation.
- Deterministic event identities.
- Event deduplication.
- Feature aggregation.
- Transactional outbox.
- Outbox retries.
- Consumer restart recovery.
- Event-triggered analysis.
- Complete retention lifecycle.
- Frontend-to-backend integration.

Use isolated test environments and databases.

Clearly distinguish:

- Passing tests.
- Failing tests.
- Skipped tests.
- Tests that could not be executed.
- Historical test results.

Never claim that a test passed unless it was actually executed successfully.

---

## 25. Progress Tracking

Maintain `PROGRESS.md` as the primary implementation tracker.

Use the following status categories:

- Verified working.
- Implemented but not runtime-verified.
- Partially implemented.
- Not implemented.
- Broken.
- Blocked.
- Pending verification.

For each completed development task, record:

- Task name.
- Implementation summary.
- Files created.
- Files modified.
- Tests executed.
- Actual test results.
- Remaining limitations.
- Outstanding dependencies.
- Next recommended task.

Do not mark a feature as completed solely because code exists or because it is documented in the report.

Maintain an accurate record of actual implementation progress.

---

## 26. Expected Response Format After Each Development Task

Provide a concise but technically complete report containing:

### Task Summary

What was requested and what was implemented.

### Technical Explanation

Important concepts, architecture, and implementation decisions.

### Files Created or Modified

Exact repository-relative file paths.

### Testing

Exact commands executed and actual test results.

### Issues and Limitations

Unresolved problems, compatibility concerns, and remaining work.

### Progress Update

Changes made to the project tracker.

### Next Task

The next logical development step.

The developer is an engineering student who wants to understand the technologies used in the project.

Explain unfamiliar technical concepts clearly without sacrificing correctness.

---

## 27. Immediate Development Priority

The immediate task is Phase 1: Codebase Audit and Stabilization.

Before adding new features:

- Inspect the actual repository.
- Verify the existing implementation.
- Establish a clean development environment.
- Verify dependency compatibility.
- Check database migrations.
- Verify saved machine-learning artifacts.
- Run the existing test suite.
- Establish a reproducible application startup process.
- Identify and resolve critical existing issues.
- Update the implementation roadmap.

Do not immediately implement Kafka, retrain machine-learning models, rebuild the frontend, or introduce large architectural changes.

After Phase 1 is successfully established, proceed to Kafka infrastructure and event-driven integration.

---

## 28. Final Definition of Success

AURA is considered successfully completed when the following workflow is demonstrable:

1. Synthetic customer behavioural events are generated.
2. Events are published to Kafka.
3. Incoming events are validated.
4. Invalid events are routed to a dead-letter queue.
5. Duplicate events do not produce duplicate state changes.
6. Valid events are durably persisted.
7. Customer features are updated.
8. Validated events trigger appropriate customer analysis.
9. DetectAgent identifies risk signals.
10. DiagnoseAgent generates evidence-backed explanations.
11. PredictAgent generates churn estimates.
12. StrategyAgent ranks suitable retention actions using MCIA.
13. An authorized human approves or rejects a recommendation.
14. Approved actions are executed in a simulated environment.
15. Rejected actions are not executed.
16. Duplicate execution is prevented.
17. The entire process is auditable.
18. The frontend displays relevant workflow information.
19. The application can be reproduced and tested locally.
20. The complete core system works without paid APIs or additional financial expenditure.

The objective is to build a technically meaningful, reliable, explainable, and demonstrable event-driven customer retention decision-support platform.