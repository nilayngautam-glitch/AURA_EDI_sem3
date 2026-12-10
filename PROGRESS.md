# AURA implementation status

Updated 2026-12-10. The November notes below retain the historical implementation and verification record.

## Review Task 3 — Kafka ingestion, SQLite ledger and outbox

- Raw Kafka consumer validates the envelope, UUIDv5, partition key, tenant and customer ownership. It commits offsets synchronously after the SQLite transaction or acknowledged DLQ publication. Database or transport failures stop the worker at a retryable position. DLQ records contain reason codes, source offsets, and size and digest metadata.
- Reused the `CustomerEvent` primary key with SQLite conflict handling. The ledger insert, rolling feature snapshot and outbox row share one transaction. Revision `0003_event_ingestion` adds `customer_stream_state` and `event_outbox`. `python -m alembic upgrade head` and `python -m alembic check` passed on fresh SQLite and a read-only-sourced disposable copy of the existing revision `0002_llm_usage` database.
- A declared observation start excludes older events from feature aggregation. The customer watermark only moves forward. Imported values stay until stream coverage spans the relevant window. The resulting stream-only snapshot can update 30-day logins and support creations, 90-day payment failures, and whole days since the latest observed login. Unresolved tickets, API error rate and other features retain their existing values. Feature windows advance with event time.
- **Real Kafka** — Seeded NHPP with five synthetic customers and a 35-day observation window in a disposable SQLite database. All **202** events were delivered and accepted, yielding **202** ledger rows and **202** outbox rows. All **5** customers had a feature change. Kafka acknowledged all **202** relay publications, SQLite marked all published, and the verification consumer matched all **202** validated envelopes and keys. Restarting the raw worker with the same group classified **3** replays as duplicates and sent **1** invalid envelope to the DLQ. The verified replay produced no ledger, feature or outbox changes.
- **Tests** — With `AURA_TEST_KAFKA=127.0.0.1:19092`, `python -m pytest -q -s -p no:cacheprovider --tb=short` passed **56 tests in 44.45 s**, including the 41 existing tests and the real-broker check. Also covered transaction rollback, DLQ-before-commit ordering, failed publication retry, and repeating a Kafka-acknowledged outbox item after its SQLite publication status failed to commit.
- Run the worker and relay with the [PowerShell ingestion demo](docs/EVENT_INGESTION.md). The local relay uses a single process and provides at-least-once delivery. Validated consumers must deduplicate stable IDs.
- **Next task** — Connect the validated Kafka topic to tenant-scoped, repeat-safe LangGraph analysis and preserve the mandatory human approval gate.

## Review Task 2 — Event contract, NHPP and raw Kafka publication

- Added version 1 Pydantic behavioural events with UTC normalization, a feature-typed payload, and a canonical UUIDv5 based on tenant, customer, event type, UTC timestamp and sequence. The CLI reads the existing tenant-scoped customer records. The legacy simulator and manual analysis paths are separate.
- Implemented seeded NHPP thinning with a daily sinusoidal intensity, per-event peaks and feature-scaled means. Per-customer streams are merged in timestamp order. Customer rows are batched and events stream to an idempotent Kafka producer with all acknowledgements. The CLI reports delivery outcomes and can validate acknowledged offsets with a fresh, non-committing consumer.
- **Real broker verification** — Five supplied synthetic customers loaded into a disposable migrated SQLite database, seed 42, UTC start 2026-12-01, seven-day window. Dry run generated **40**. Publication to `aura.events.raw` on `127.0.0.1:19092` generated **40**, delivered **40**, and reported **0** failures. The verification group received and validated **40**, matching identities and partition keys with **0** missing. Existing Kafka topic data was retained.
- **Tests** — `python -m pytest -q -p no:cacheprovider --tb=short` passed all **41** tests using an isolated database and graph checkpoint. The 11 new checks cover envelope validation, IDs, JSON, keys, UTC bounds, reproducibility, and intensity variation.
- See the [event contract and PowerShell demo](docs/BEHAVIOURAL_EVENTS.md) and [local broker setup](docs/KAFKA_LOCAL_WINDOWS.md). The 12,000-customer, 30-day configuration is supported by the CLI. The broker verification used five customers.
- **Next task** — Implement raw ingestion, tenant/customer validation, and a replay-safe ledger, feature update and outbox transaction, with DLQ routing for rejected events.

## Review preparation — Windows checkpoint and native Kafka

- Created local Git checkpoint `bd73e12` for the verified application and both recovered model artifacts. Reviewed staged paths for secrets and local artifacts. The real environment file, virtual environments, SQLite databases and sidecars, Kafka runtime storage, and the local project report were outside the checkpoint. The original ignore-listed pickle remains on disk.
- Captured `python -m pip freeze` from the passing Windows x64 Python 3.14.2 environment in `requirements-windows.lock.txt`. The baseline uses NumPy 2.4.2, pandas 3.0.5, scikit-learn 1.9.1, XGBoost 3.4.1, joblib 1.6.0, FastAPI 0.166.0, LangGraph 1.3.1, Streamlit 1.68.0, SQLAlchemy 2.1.10, Alembic 1.20.1 and pytest 9.2.0. The optional Kafka client is pinned separately at `confluent-kafka==2.15.1`; the Windows CPython 3.14 wheel installed successfully.
- Java and Kafka were initially absent. Downloaded and checksum-verified portable Temurin Java 21.0.13.1 and Apache Kafka 4.1.2, then started a real loopback-only KRaft broker on `127.0.0.1:19092`. The startup script initializes the ignored broker storage on first use.
- `python scripts/kafka_smoke.py` created `aura.events.raw`, `aura.events.validated`, and `aura.events.dlq` and verified acknowledged produce/consume round trips on the dedicated `aura.kafka.smoke` topic at partition 0, offsets 0 and 1. After restarting with the same storage and moving broker logs into the ignored runtime directory, the round trip passed at offset 2. See [Windows Kafka startup and verification](docs/KAFKA_LOCAL_WINDOWS.md). Application event processing is the next work item.
- `python -m pip check` reported no broken requirements. `python -m alembic upgrade head` passed on a disposable SQLite database, and `python -m pytest -q -p no:cacheprovider --tb=short` passed all 30 tests in 24.66 seconds with an isolated graph checkpoint and disabled LLM calls.
- Reordered [the implementation plan](IMPLEMENTATION_PLAN.md) around the 11 December 2026 review. Next, define the event envelope and publish a small, reproducible NHPP workload to `aura.events.raw`.

## Phase 1, Task 1.1 — XGBoost artifact recovery and Windows inference

**Root cause confirmed.** The archive copy at `D:/AURA.zip` passed ZIP CRC validation and matched the working 292,147-byte pickle byte for byte. Its SHA-256 is `1aa8a7799c92c01524b0c451c64a24ab1ab6483ea3b64b3a0619d3851fd8afe0`. Joblib reached `Booster.__setstate__` and the native `XGBoosterUnserializeFromBuffer` rejected the memory snapshot with `XGBoostError: input stream corrupted`. The archived configuration stores the platform-specific RNG state as decimal text and the Windows runtime serializes it as hex. Substituting only a locally serialized RNG value in memory made the original snapshot deserializer succeed. The embedded 240-tree model loaded through XGBoost's native model loader. Neither probe wrote to the original artifact.

- Used the existing native Windows venv with metadata-matching Python 3.14.2, XGBoost 3.4.1, scikit-learn 1.9.1, NumPy 2.4.2, pandas 3.0.5 and joblib 1.6.0. WSL was available but had no installed distributions, and no local Docker or Podman CLI was available. The archive and checkout contained no separate fitted preprocessing or native booster artifacts before recovery.
- Exported `ml/artifacts/churn-v1-xgboost.ubj` from the embedded fitted classifier and `ml/artifacts/churn-v1-preprocessor.joblib` from the original fitted preprocessing. The original pickle, metadata and feature schema were preserved. The Windows-compatible package still requires a compatible sklearn/joblib stack for the preprocessing component.
- Compared both probability columns for all 12,000 supplied synthetic rows against the recovered original pipeline, including a check using the original snapshot loader with only its RNG string adapted in memory. Maximum absolute probability difference was **0.0** and all 12,000 binary decisions matched at **0.38**. The archived smoke prediction also matched exactly. On 2,400 held-out rows the recorded confusion matrix, ROC-AUC (0.6475255498988619) and average precision (0.41807485589909654) were reproduced. The regression test allows an absolute tolerance of `1e-7` for its historical probability, approximately one float32 spacing near 1.
- The inference loader rebuilds a fitted pipeline from the trusted joblib preprocessor and native classifier, checks schema order and binary class order `[0, 1]`, and retains model version `churn-v1` and the existing threshold policy. It prefers the verified pair for the bundled default, including existing `AURA_MODEL_PATH=ml/artifacts/best_model.pkl` settings. Explicit constructor paths retain their format and a different snapshot at the legacy default path is loaded as requested. A native model path can also be supplied directly with its fitted preprocessing, schema and metadata beside it.
- Portable SHA-256 values are `b0dd0568e5b6762c28811c35dfcf97678e2338fb5dbd78075df28617aad36fe6` (274,017-byte UBJSON) and `0e2b13ee7cbe12efa521465cc48f7485f557196a39e190b13f3b41e6fd4beb6b` (2,950-byte joblib).

**Verification** — `python -m alembic upgrade head` passed against disposable SQLite. `python -m pytest -q -p no:cacheprovider --tb=short` passed **30 tests**, including the 29 existing tests and the new portable artifact regression for direct inference and PredictAgent. Existing tests exercised LangGraph approval and rejection, simulated execution, duplicate execution prevention and the authenticated Streamlit journey. The app database and graph checkpoint paths were isolated and LLM calls were disabled.

**Files** — Created the two portable model artifacts and `tests/unit/test_portable_model.py`. Updated `ml/inference/predict.py`, `.gitignore` and `PROGRESS.md`. No retraining or application-data changes.

**Next task** — Make the verified Windows setup reproducible from a clean checkout using an explicit dependency lock and documented PowerShell commands. Protect the Git and container build contexts before broader deployment verification.

## December baseline audit

This section records the pre-recovery audit. Task 1.1 above records the current Windows inference and test results.

### Current architecture and source evidence

Streamlit (`frontend/app.py`, `frontend/api.py`) serves ten operator pages and calls tenant-scoped FastAPI HTTP routes in `backend/main.py`. The backend manages customers, datasets, authentication, workflows and reports. SQLAlchemy persists application state in SQLite by default. Compose provides an optional PostgreSQL configuration. LangGraph uses a separate SQLite checkpoint file.

Manual single-customer and batch routes call `_start_workflow_for_customer`. It looks up tenant-owned features, regenerates a synthetic timeline, persists simulated events and audit metadata, and invokes Detect → Diagnose → Predict → Strategy. Detect uses rules over features and event evidence. Diagnose uses deterministic evidence-linked summaries with optional structured LLM assistance. Predict loads a fitted preprocessing/XGBoost pipeline and enforces the schema. Strategy applies eligibility and tenant policies to MCIA candidates. LangGraph interrupts for human review. Approval can resume into ExecuteAgent, which rechecks role, approval and ownership and writes an idempotent simulated execution record. Rejection suppresses execution for that recommendation. NetworkX renders descriptive customer-event-indicator associations. The WebSocket polls status and audit records for UI consumption.

The offline pipeline in `ml/training/train.py` contains validation-aligned preprocessing, three candidate classifiers, training-only cross-validation and capacity-constrained threshold selection. The four synthetic CSVs and the fitted artifact and metadata are present locally. Recorded XGBoost results are held-out ROC-AUC 0.6475 and, at threshold 0.38, precision 0.4922, recall 0.3156, F1 0.3846 and flagged rate 18.63%. These are historical synthetic benchmark results.

### Report comparison

Report §§4.3, 5.2–5.4, 5.8 and 12.5 describe the final event pipeline and MCIA. The report describes the stream as integrated, while the audited source contains the following:

| Requirement | Status and evidence |
|---|---|
| NHPP simulator | Partial. `backend/services/event_simulator.py` uses a fixed date anchor, four capped feature-derived event counts (at most 31 total) and seeded random offsets. There is no time-varying Poisson intensity or streaming producer. |
| Kafka, topics, and DLQ | Missing. No broker in Compose, Kafka dependency, producer/consumer, raw/validated/DLQ topic wiring or consumer offset management in source. |
| Event schema and tenant validation | Missing for ingestion. Authenticated customer lookup, dataset validation and Pydantic analysis inputs exist. No raw event envelope validator or incoming tenant/customer ownership check exists. |
| Ledger and event deduplication | Partial. `CustomerEvent` persists simulated rows during analysis. The tenant plus synthetic ID is hashed with UUIDv5, with a primary key and a pre-insert lookup. The report's canonical tenant/customer/type/timestamp/sequence identity and replay-safe ingest transaction are absent. Current concurrent requests can race between lookup and insert. |
| Feature updates and transactional outbox | Missing. No stream feature aggregation, outbox schema/write, or relay. The analysis transaction writes events, the run and an audit record. |
| Event-triggered analysis | Missing. Single and batch API requests initiate analysis, then generate evidence. The WebSocket emits audit and agent metadata and does not initiate analysis. |
| MCIA | Partial. `backend/mcia/optimizer.py` uses six actions, static 1–5 ratings divided by five, and normalized weights defaulting to 0.25 each for money/time/relation/feasibility. Strategy filters candidates using feature and policy rules. The report specifies benefit and segment-fit proxies per customer, min-max scaling across the eligible set, weights 0.40/0.25/0.20/0.15 for benefit/fit/cost/time, and budget and cooldown constraints. |
| Core application | Source implemented. Ten Streamlit pages, tenant and role checks, CSV validation/import, model reports, descriptive graphs, optional LLM fallback, approvals, simulated executions, audit and feedback, and CSV/PDF reporting. See fresh verification for exercised paths. Stream monitoring remains missing. |

### Environment and engineering risks

- Windows system Python is 3.14.2 and initially lacked pytest and the app dependencies. The copied `.venv` uses a Unix layout and lacks `Scripts/python.exe`. Use a fresh Windows venv and invoke its interpreter directly from the repo root. The model metadata records Python 3.14.2, NumPy 2.4.2, pandas 3.0.5, scikit-learn 1.9.1, XGBoost 3.4.1 and joblib 1.6.0. Match these for the trusted joblib artifact. The Python 3.12 Docker base and broad dependency ranges need separate artifact verification.
- Tests use FastAPI TestClient, Streamlit AppTest, in-memory SQLAlchemy fixtures, saved model inference and supplied CSVs. TestClient's HTTP client support should be declared explicitly instead of depending on transitive installation. Set independent values for the application database and LangGraph checkpoint path before tests. Alembic reads process environment variables. Uvicorn's `--env-file` applies to its own process, so supply equivalent settings to Alembic explicitly.
- Git has an unborn `main` branch with no commits. Local `.env`, DB files and model pickle are ignored, but SQLite `-wal` and `-shm` files can be staged. The Dockerfile uses `COPY . .` without a `.dockerignore`, exposing local build inputs such as the environment file, databases and copied venv to the image if present. The ignored pickle needs a documented trusted provisioning route for a fresh checkout.
- Alembic revision `0001_initial` imports live ORM metadata and calls `create_all`. It already includes the table added by `0002_llm_usage`, which masks the overlap using `checkfirst`. The baseline can drift as live ORM definitions change. Application test fixtures use metadata creation and do not exercise migrations. The existing DB main file was inspected with read-only immutable SQLite access and reports `0002_llm_usage`; this probe reads the main file without WAL replay.
- The review route commits a decision before resuming the checkpoint. A crash or exception can leave the decision persisted while the workflow needs recovery, and ordinary review retries require pending status. Review concurrency on SQLite and recovery across the SQL and checkpoint files need verification.
- The WebSocket accepts a bearer token in a query parameter, which can be exposed by access logging. Its single timestamp cursor across two separately limited queries can miss rows, and later agent status updates reuse the original start timestamp. Streamlit uses HTTP for operator actions.
- The optional LLM gateway defaults to deterministic behavior without configuration. Its configured path requires a nonempty API-key value and supports an OpenAI-compatible endpoint. A local Ollama setup was outside this audit. Keep external credentials absent in default local development.
- `/api/health` checks the default artifact path for existence. It does not load the pipeline, honor a model path override for readiness, or verify database connectivity. Treat a healthy HTTP response as a process check.

### Fresh Windows runtime verification

- Created a temporary native Windows venv using Python 3.14.2. Installed `requirements.txt` with the five ML versions above pinned and explicit `httpx`. The environment resolved FastAPI 0.166.0, Starlette 1.10.0, LangGraph 1.3.1, Streamlit 1.68.0, SQLAlchemy 2.1.10, Alembic 1.20.1 and pytest 9.2.0. `python -m pip check` passed.
- On a disposable SQLite database, `python -m alembic upgrade head` applied both revisions, `python -m alembic current` showed `0002_llm_usage (head)`, and `python -m alembic check` found no new upgrade operations. PostgreSQL and Compose were not run. No compatible container CLI was available.
- Started both Uvicorn and Streamlit on temporary loopback ports. `/api/health` and `/_stcore/health` each returned HTTP 200. The servers were stopped after the check. Browser interaction was outside this check.
- **Blocked on Windows:** a direct `ChurnPredictor` load of the supplied `best_model.pkl` failed at XGBoost booster deserialization with `XGBoostError: input stream corrupted` even with the exact recorded ML versions. This establishes a restore failure in the tested environment. Cross-platform snapshot incompatibility and artifact integrity still need to be distinguished using a known-working reference runtime. No model training, changes to artifact files, or existing database migrations were performed.
- **Full suite:** `python -m pytest -q -p no:cacheprovider --tb=short` executed all 29 tests using the native venv, a separate checkpoint file, and disabled LLM calls. **17 passed, 12 failed, 0 skipped in 25.61 s.** Passing paths include tenant authentication and isolation, demo import, dataset upload, PDF activity reports, WebSocket tenant filtering, simulator/graph behavior, basic MCIA ordering, and the Streamlit login render. Each failing path showed the booster deserialization error directly or in the underlying API/workflow logs. The authenticated Streamlit journey and approval/rejection and simulated execution tests could not complete after Predict failed. The prediction API returns HTTP 422 for the model-load error, the threshold report returns 500, and the analysis API records a failed run and returns 500. The incomplete-feature test checks only HTTP 422 and can pass for the wrong reason under this failure.
- Python compiled all 40 audited sources in memory without writing bytecode.

**Audit files** — Created `AGENTS.md` and updated `PROGRESS.md` and `IMPLEMENTATION_PLAN.md`. Application source, dependency manifests and data were outside the edit scope.

**Next task** — Verify the artifact in a known-working reference runtime and establish Windows inference parity with the original fitted pipeline. See [IMPLEMENTATION_PLAN.md](IMPLEMENTATION_PLAN.md).

## Historical implementation summary

- Preserved and validated the four supplied data files (12,000 complete records; 9,600 train and 2,400 held-out test; 34 input features). Identifier and target are excluded from model inputs.
- Trained Logistic Regression, Random Forest, and XGBoost with training-only cross-validation. Original fixed-0.50 comparison reports are retained as `model_comparison_initial.*`.
- Selected operational threshold 0.38 using training-only out-of-fold predictions under a configured 20% outreach capacity. Evaluated it once on the held-out test split. Report includes threshold metrics, confusion matrix, precision-recall and threshold plots, top-K ranking metrics, and Brier score diagnostic. Server can override through `AURA_PREDICTION_THRESHOLD`.
- Persisted SQLAlchemy schema and Alembic migrations for tenants, users/memberships, customers/events, datasets, model metadata, predictions, analysis, agent runs, recommendations, approvals, simulated executions, outcome feedback, audit, and LLM usage. SQLite is local default; PostgreSQL is supported.
- Signup, login/logout, password hashing, bearer sessions, role checks, tenant-scoped access, owner/admin user management, tenant MCIA and LLM settings, dataset validation/import, and 12,000-row demo import.
- Five coordinated agents (Detect, Diagnose, Predict, Strategy, Execute) using a persistent SQLite-checkpointed LangGraph. Approval is a real interrupt/resume checkpoint. Recommendation records are tenant-scoped; execution rechecks reviewer role and approval, is idempotent, and only records an explicitly simulated action. Outcomes are manual follow-up and do not imply causal retention.
- Central optional LLM Gateway; customer IDs are omitted from LLM context, tenant authorization and daily usage limits are checked, structured outputs are validated, and deterministic fallbacks keep core operation available without credentials.
- Streamlit authentication, dashboard, paginated customers, analysis results, model/threshold report, observational graph explorer, recommendations and approvals, history, CSV exports, PDF download, MCIA/LLM/user settings, and dataset import/validation.
- Added an in-app user guide and authenticated AppTest journey covering dashboard/customer navigation, profile, analysis, approval, simulated execution, and the remaining major page renders. Fixed mixed-type profile attribute rendering, a review-form button deadlock, and overly wide activity tables/settings readouts.
- Tenant-authenticated WebSocket event feed at `/api/events?token=...`; it emits tenant-local audit/agent status metadata. Streamlit pages retain HTTP polling/refresh as fallback.
- Docker image and Compose stack for PostgreSQL, API, and Streamlit. Migrations run at API container startup; DB and runtime checkpoint data use persistent volumes.
- OpenAPI at `/docs`; architecture, security, database, API, ML, causal limitations, execution, testing, and deployment docs are maintained in `docs/`.

## Historical measured model results

CV model selection chose XGBoost (training CV ROC-AUC 0.6278). At fixed 0.50 threshold, held-out accuracy 0.7108, precision 0.5108, recall 0.1019, F1 0.1699, ROC-AUC 0.6475, PR-AUC 0.4181. At operational threshold 0.38, held-out precision 0.4922, recall 0.3156, F1 0.3846, specificity 0.8667, FPR 0.1333, FNR 0.6844, flagged rate 18.63%, Brier score 0.1949. This is synthetic data and does not establish real-world validity.

## Previously recorded limitations

- The dataset has no defensible randomized intervention, treatment, and confounder design. Causal Explorer is an observational/hypothesis view only; no DoWhy/EconML effect estimate is produced.
- Event timelines are deterministic simulations based on aggregate features, not observed product events.
- The LLM provider is optional and configured server-side; no provider key is included. Fallbacks are deterministic.
- WebSocket pushes minimal status/audit metadata; Streamlit currently uses its HTTP polling/refresh flow rather than maintaining a persistent socket.
- PDF export is an activity summary. CSV exports include model and tenant recommendation records; there is no claim of ROI or retention.
- No external CRM, messaging, billing, or support integrations exist. Execution is simulation only.
- Set a strong stable `AURA_SECRET_KEY` for multi-worker deployments and session persistence. Local generated secret is process-scoped.
- Docker Compose configuration is provided but requires a container runtime and secrets supplied by the operator; it has not been exercised in this workspace.

## Historical verification (November 2026)

- Root cause confirmed: the local `.env` sets `AURA_PREDICTION_THRESHOLD=` to an empty value. `float('')` failed during predictor initialization, which broke prediction and endpoints that load model threshold details. Blank or whitespace values now use the trained metadata threshold; invalid nonblank values return a clear configuration error. Numeric feature validation names the invalid field.
- API/workflow diagnostics now attach an `X-Request-ID`, include it in safe API errors, and log unhandled request/workflow exceptions with method/path or workflow IDs and tenant/user context. Workflow error rows contain exception type and a log reference, not customer feature values.
- Fresh isolated SQLite database `/private/tmp/aura_audit_fresh.sqlite`: `alembic upgrade head` passed through `0002_llm_usage (head)`. The application ran with an explicitly blank threshold environment value.
- Fresh-browser workflow passed on a new isolated owner tenant: sign-up, dashboard, import all 12,000 demo records, open `CUST_00001`, run Detect/Diagnose/Predict/Strategy, and reach the approval interrupt. An owner approved one recommendation; the resumed workflow recorded one simulated Execute action visible in History. Two other recommendations were rejected and show rejected status; no execution is associated with them. After both decisions the run reached `completed`.
- Browser review covered sign-in and all ten workspace pages, including model report and Settings sections. At the available default 840×792 browser viewport, the reviewed layouts, charts, tables, status labels, empty states, and navigation rendered without a blocking visual defect. This was not a separate 1280×720 viewport run.
- `python3 -m pytest -q` — **29 passed**, 14 third-party deprecation warnings.
- `python3 -m compileall -q backend frontend ml scripts tests` and `git diff --check` — passed.
- Git reports the project files as untracked in this workspace. `git diff --check` exited successfully, but Git has no tracked source diff to inspect.
- Docker, Podman, and Nerdctl are unavailable; PostgreSQL/Compose build, container health checks, and persistent-volume behavior remain unverified.
