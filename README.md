# AURA | AI-Powered User Retention Analytics

AURA is a local-first academic prototype for customer-retention decision support. It combines a fitted churn model with synthetic behavioural events, descriptive evidence and human-reviewed intervention simulation. The core demo needs no paid services or external API credentials.

## Problem statement

A churn score helps identify customers who may need attention. An operator still needs to assess the evidence, compare suitable interventions under operational constraints and record who approved an action. AURA connects those steps in one workflow.

## Key features

- Import the supplied synthetic dataset or validate and load a compatible customer CSV into a tenant workspace.
- Run on-demand analysis and inspect churn predictions, customer features and descriptive event graphs.
- Optionally stream seeded synthetic events through Kafka. Validation, a replay-safe ledger and a transactional outbox support feature updates and event-triggered analysis.
- Compare eligible retention actions using multi-criteria intervention analysis (MCIA) and inspect each score's contributions.
- Record approval, rejection and audit history. Duplicate-protected simulated execution requires explicit approval from an authorized human.

## System architecture

```mermaid
flowchart LR
    UI[Streamlit] --> API[FastAPI]
    API --> G[LangGraph]
    S[Synthetic event generator] --> K[Local Kafka]
    K --> E[Validation, ledger and outbox]
    E --> G
    G --> A[Detect, Diagnose, Predict, Strategy]
    A --> R[Persistent human review]
    API --> R
    R -->|Authorized approval| X[Simulated execution]
    API --> D[(Application database)]
    E --> D
    G --> C[(SQLite checkpoints)]
```

| Layer | Technologies |
| --- | --- |
| UI and API | Streamlit, Plotly, FastAPI, Pydantic |
| Persistence and access | SQLAlchemy, Alembic, SQLite, tenant-scoped bearer authentication |
| Workflow and evidence | LangGraph, NetworkX |
| Model and preprocessing | XGBoost, scikit-learn, pandas, joblib |
| Optional streaming | Apache Kafka in KRaft mode, confluent-kafka |
| Verification | pytest, Streamlit AppTest |

See the [system architecture](docs/SYSTEM_ARCHITECTURE.md) and [execution lifecycle](docs/EXECUTION_LIFECYCLE.md).

## Installation

From the repository root, use native Windows x64 Python **3.14.2** and PowerShell.

```powershell
py -3.14 -m venv .venv-win
$py = './.venv-win/Scripts/python.exe'
& $py --version
& $py -m pip install -r requirements-windows.lock.txt
& $py -m pip check
```

The fitted XGBoost model, trusted joblib preprocessing, feature schema and metadata are tracked in [ml/artifacts](ml/artifacts). Keep all four files together. The manual demo needs neither Java nor Kafka. See the [deployment guide](docs/DEPLOYMENT_GUIDE.md) for other platforms and the Docker Compose configuration.

## Demo

### Manual analysis

In the API terminal, from the repository root:

```powershell
$py = './.venv-win/Scripts/python.exe'
New-Item -ItemType Directory -Force .runtime/manual | Out-Null
$env:AURA_DATABASE_URL = 'sqlite:///./.runtime/manual/app.sqlite'
$env:AURA_GRAPH_CHECKPOINT_PATH = '.runtime/manual/graph.sqlite'
$env:AURA_MODEL_PATH = 'ml/artifacts/churn-v1-xgboost.ubj'
$env:AURA_PREDICTION_THRESHOLD = ''
$env:AURA_LLM_PROVIDER = 'disabled'
& $py -m alembic upgrade head
& $py -m uvicorn backend.main:app --host 127.0.0.1 --port 8000
```

In a second PowerShell terminal, from the same root:

```powershell
$env:AURA_API_URL = 'http://127.0.0.1:8000'
./.venv-win/Scripts/python.exe -m streamlit run frontend/app.py --server.address 127.0.0.1
```

Open **http://127.0.0.1:8501**, create an organization account and select **Load supplied AURA demonstration dataset**. Open a customer profile and run an analysis. In **Retention center**, review the evidence and approve a recommendation for simulation or reject it. **History & activity** shows the recorded outcome. API docs are at **http://127.0.0.1:8000/docs**.

The API generates a signing key when one is unset. Sign in again after restarting it, or set a private, high-entropy `AURA_SECRET_KEY` in the API terminal for stable sessions. See the [user guide](docs/USER_GUIDE.md).

### Kafka streaming

Stop the manual demo to free the default ports. Install the optional Kafka client and follow the [local Java and Kafka setup](docs/KAFKA_LOCAL_WINDOWS.md) to start a broker on `127.0.0.1:19092`.

```powershell
./.venv-win/Scripts/python.exe -m pip install -r requirements-kafka.txt
powershell.exe -NoProfile -ExecutionPolicy Bypass -File scripts/start_demo.ps1
powershell.exe -NoProfile -ExecutionPolicy Bypass -File scripts/run_demo.ps1
powershell.exe -NoProfile -ExecutionPolicy Bypass -File scripts/demo_status.ps1
```

The launcher provisions a demo owner and imports the synthetic data into an isolated runtime profile. Follow the [demo guide](DEMO_GUIDE.md) for sign-in, review and replay. Stop the profile after the walkthrough:

```powershell
powershell.exe -NoProfile -ExecutionPolicy Bypass -File scripts/stop_demo.ps1
```

## Machine-learning evaluation

The dataset contains **12,000 synthetic records** with 34 input features, a customer identifier and a churn label. Logistic Regression, Random Forest and XGBoost were compared using three-fold stratified cross-validation on 9,600 training rows. XGBoost was selected with mean training CV ROC-AUC **0.6278**.

| XGBoost on the 2,400-row held-out synthetic test split | Threshold 0.50 | Threshold 0.38 |
| --- | ---: | ---: |
| Precision | 0.5108 | 0.4922 |
| Recall | 0.1019 | 0.3156 |
| F1 | 0.1699 | 0.3846 |

Held-out ROC-AUC was **0.6475** and average precision was **0.4181**. Accuracy at 0.50 was **0.7108**. The default threshold of **0.38** maximized F1 among candidates that satisfied a **20%** flagging cap on training-only out-of-fold predictions. It flagged **18.63%** of held-out records with **0.8667** specificity. See the [ML methodology](docs/ML_METHODOLOGY.md), [model comparison](ml/reports/model_comparison.csv) and [threshold evaluation](ml/reports/threshold_evaluation.json).

## Testing

From the repository root, use a disposable application database and separate LangGraph checkpoint file:

```powershell
$py = './.venv-win/Scripts/python.exe'
$testRoot = ".runtime/test-$([guid]::NewGuid())"
New-Item -ItemType Directory -Force $testRoot | Out-Null
$env:AURA_DATABASE_URL = "sqlite:///$testRoot/app.sqlite"
$env:AURA_GRAPH_CHECKPOINT_PATH = "$testRoot/graph.sqlite"
$env:AURA_MODEL_PATH = 'ml/artifacts/churn-v1-xgboost.ubj'
$env:AURA_PREDICTION_THRESHOLD = ''
$env:AURA_LLM_PROVIDER = 'disabled'
Remove-Item Env:AURA_TEST_KAFKA -ErrorAction SilentlyContinue
& $py -m alembic upgrade head
& $py -m alembic check
& $py -m pytest -q
```

The repository preparation run passed **72 tests**, with **2 real-broker tests skipped**. To enable those tests, install `requirements-kafka.txt`, start a local test broker and set `$env:AURA_TEST_KAFKA = '127.0.0.1:19092'` before running pytest. A previous Windows run with the broker passed **74 tests**, including both integrations. See [progress and verification](PROGRESS.md) and the [testing report](docs/TESTING_REPORT.md).

## Limitations

- Synthetic data and simulated events limit external validity. Held-out churn recall remains low.
- Graph evidence is descriptive and MCIA is a heuristic utility. Causal effects, retention lift and ROI remain unmeasured.
- Execution is simulated. There is no integration with external messaging, CRM, support or billing systems.
- Kafka evidence comes from single-machine rehearsals. Event throughput, latency and broader recovery have not been benchmarked. Docker Compose and PostgreSQL require separate verification.

## Future scope

- Verify clean installations across platforms and exercise PostgreSQL and container deployment.
- Measure event throughput, processing latency and consumer lag, and extend broker and workflow recovery tests.
- Evaluate model calibration, subgroup performance and drift. Study intervention impact with suitable data.
- Extend security hardening, operational monitoring and authenticated UI verification.

See the [implementation plan](IMPLEMENTATION_PLAN.md), [API documentation](docs/API_DOCUMENTATION.md), [dataset documentation](docs/DATASET_DOCUMENTATION.md) and [security documentation](docs/SECURITY_DOCUMENTATION.md).
