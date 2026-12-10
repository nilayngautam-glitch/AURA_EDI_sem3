# AURA implementation plan

Updated for the college review on 11 December 2026. See [PROGRESS.md](PROGRESS.md) for implementation and runtime evidence.

## Review sequence

| Order | Work | Demo acceptance |
|---|---|---|
| 1 | Preserve the verified app and fitted artifacts. Run native local Kafka in KRaft mode. | Safe Git checkpoint and a real broker round trip with raw, validated and dead-letter topics provisioned. |
| 2 | Define a versioned event envelope and seeded NHPP generator. Publish a small synthetic workload keyed by tenant and customer. | The same seed and inputs reproduce the stream. A raw-topic consumer sees real Kafka records with stable IDs. |
| 3 | Validate events and tenant/customer ownership. Persist accepted records, replay-safe model-compatible feature updates and outbox entries in one SQLite transaction. Send rejected envelopes to the DLQ. | One valid event changes the intended feature once. Replaying it is harmless and a malformed event reaches the DLQ. |
| 4 | Relay the outbox to the validated topic and connect it to the existing LangGraph workflow with repeat protection. | Validated input starts analysis once and reaches the mandatory human review gate. A relay failure leaves pending work available for retry. |
| 5 | Align MCIA scoring with the report and expose event provenance, analysis status and reviewed interventions in the existing Streamlit pages. | A reviewer can trace an event to a feature update and sourced recommendation, then approve or reject it. |
| 6 | Rehearse a small deterministic end-to-end scenario and run the application tests. | Show one accepted event, one replay and one rejected event. Demonstrate approval and simulated execution, rejection and duplicate-execution prevention. |

For the review, use Windows, SQLite, the recovered churn-v1 artifacts, and the existing UI and approval controls. Production deployment, PostgreSQL verification, broader dependency reproducibility, migration refactoring, model retraining and tuning, SHAP, extensive benchmarking, security hardening, and UI redesign are deferred.

## Post-review backlog

| Priority | Work | Acceptance criteria |
|---|---|---|
| Baseline | Windows model recovery and probability parity are complete. After the review, verify the captured lock from a clean checkout and document the full application startup. | A clean Windows environment can install, migrate a disposable database, score a known synthetic fixture with reference parity, run the suite, and start the existing UI and API without external credentials. |
| P0 | Protect the Docker build context and Git from local state, establish a reviewed initial Git snapshot, and define trusted artifact provisioning for fresh checkouts. | A clean checkout can obtain the versioned artifact and reproduce the baseline. Secrets, databases and SQLite sidecars stay out of Git and images. |
| P0 | Harden persistence and review recovery. Audit historical schema revisions and migration drift. Reproduce concurrent starts and the failure window between recording a decision and resuming LangGraph. | Forward migration preserves existing data. Concurrent starts and interrupted reviews have tested outcomes and clear recovery behavior. Simulation and approval guarantees hold. |
| P1 | Specify the Kafka event envelope, event types, timestamp normalization, canonical UUIDv5 identity, and tenant/customer partition key. Add an opt-in local Kafka broker and reproducible, small-workload NHPP producer. | Same inputs and seed reproduce the same stream. Generation uses a time-varying rate independent of churn labels. Events reach the raw topic using the partition key. |
| P1 | Build a consumer with schema and tenant/customer validation, dead-letter routing, replay-safe inserts, model-compatible feature aggregation, transactional outbox and relay. Reuse the existing event table where its semantics fit. | An accepted event, aggregate update, and outbox row commit together. Duplicates leave aggregates unchanged. Offsets advance after durable processing. Invalid events and relay/restart failures have tested outcomes. |
| P2 | Schedule relevant analyses from validated events through the existing workflow. Define debounce or cooldown and downstream deduplication. Surface stream provenance, history, and health in Streamlit. | Replayed events do not schedule duplicate work. A small stream drives updated analysis through approval or rejection and simulated execution with auditable provenance. Manual analysis still works. |
| P2 | Align MCIA with report §5.8 and migrate tenant settings with explicit criterion semantics. | Eligible actions use customer-specific benefit and fit, min-max normalization with zero-range handling, report weights, applicable budget and cooldown rules, and visible score contributions. |
| P3 | Verify optional local containers and PostgreSQL. Exercise event failure recovery and measure throughput, processing latency, and lag. Review ML calibration, subgroup quality, and drift using the existing artifacts where possible. | Repeatable local runbook and measured results support the final report. Any retraining or model replacement requires explicit authorization. |

**Next implementation task** — Consume raw events, validate the contract and tenant/customer ownership, and add replay-safe ledger, feature and outbox updates in one SQLite transaction. Route rejected envelopes to the DLQ.
