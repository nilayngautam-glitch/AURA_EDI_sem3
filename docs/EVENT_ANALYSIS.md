# Event-triggered retention demo

For automated startup, workload publication and shutdown, see the [college review demo guide](../DEMO_GUIDE.md). The commands below also support running the workers individually.

The validated worker checks the canonical event envelope and key against tenant-owned ledger and outbox rows. SQLite records each event ID once before the worker commits its Kafka offset. A bounded dispatch pass groups eligible receipts by tenant and customer, links every trigger ID to one analysis run, and loads the latest persisted customer features and up to 100 linked ledger events. Historical events before the stream observation start receive a receipt but do not schedule analysis.

The dispatcher reuses Detect, Diagnose, Predict, and Strategy and stops at the existing human approval interrupt. Its audit identity is a disabled internal account without tenant memberships. Automatic analysis uses deterministic explanations. The existing approver authorization and simulated execution path remain in use.

Run one dispatcher for the SQLite demo. A pending manual or event-driven analysis defers a new event-driven run for that customer. New receipts wait until review is complete. The scheduler can recover a run linked before a worker restart and can resume a pre-review graph checkpoint. It leaves approval and execution to the API. Retain both the application database and graph checkpoint file across worker restarts.

## PowerShell

Start [local Kafka](KAFKA_LOCAL_WINDOWS.md). Use the same demo database in each terminal and in FastAPI. Use the **same checkpoint file** in FastAPI and the validated worker. Import the synthetic customer data for your demo tenant in the existing UI.

```powershell
$auraPython = '.\.venv-win\Scripts\python.exe'
& $auraPython -m alembic upgrade head
```

In terminal 1, start raw ingestion and wait for the assignment log.

```powershell
& $auraPython -m scripts.run_event_pipeline consume --group aura-review-raw --observation-start 2026-11-01T00:00:00Z
```

In terminal 2, start the validated worker before running the relay. The idle timeout closes this batch and starts analysis. Adjust the timeout or use `--limit` if the expected message count is known.

```powershell
& $auraPython -m scripts.run_event_pipeline analyze --group aura-review-analysis --idle-timeout 30 --max-runs 5
```

In terminal 3, publish a small synthetic workload and wait for the raw worker to accept it, then relay it.

```powershell
$auraTenant = '<tenant-id>'
& $auraPython -m scripts.publish_behavioural_events --tenant $auraTenant --customer CUST_04562 --seed 42 --start 2026-11-01T00:00:00Z --days 35 --verify
& $auraPython -m scripts.run_event_pipeline relay --once --batch-size 500
```

Open the existing **Retention Center** as an authorized reviewer. Approve or reject the recommendations. An approved recommendation records one simulated action. The analysis detail API exposes the event origin, triggering IDs, and model evidence. The example customer was selected using the saved model on the synthetic held-out data. Stream events and updated scores can vary by tenant because the simulator seed includes the tenant ID.

After reviewing all recommendations on the current run, drain any follow-up work using `python -m scripts.run_event_pipeline analyze --pending-only`. To split validated consumption and analysis into separate commands, use `--queue-only` first and then `--pending-only`. For a nonzero debounce interval, allow that much time after the most recent receipt before draining.
