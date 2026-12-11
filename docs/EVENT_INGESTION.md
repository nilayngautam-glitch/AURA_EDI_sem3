# Local event ingestion and outbox demo

The raw worker validates the JSON envelope, canonical UUIDv5, Kafka key, tenant and tenant-scoped customer. The existing `CustomerEvent` primary key suppresses replay through SQLite `INSERT ... ON CONFLICT DO NOTHING`. Each new row, feature update and outbox entry commits in one transaction. Manual simulation rows keep their existing provenance and remain outside the streamed aggregates.

Permanent rejections go to the DLQ with a reason code, source topic/partition/offset, byte count and SHA-256 digest. The raw payload and key stay out of the DLQ. The raw offset advances only after the SQLite transaction or DLQ publication is acknowledged. On infrastructure failure, the raw worker stops with a nonzero exit code. Restart with the same consumer group to retry the uncommitted position.

Run one outbox relay for the demo. It records an attempt, publishes the original validated envelope with its tenant/customer key, and marks the row published only after Kafka acknowledges it. The summary distinguishes Kafka acknowledgements from rows marked published. If acknowledgement succeeds and updating SQLite fails, the record remains eligible for replay with the same event ID. Validated consumers must deduplicate by event ID.

## Feature policy

Declare `--observation-start` once for the demo database and keep it fixed across restarts. It establishes coverage for the stream for each customer. Earlier events can enter the ledger and outbox but have no effect on features. Within the observation period, the maximum accepted timestamp for a customer is the event-time watermark. Late events can change counts within a current rolling window, and older events cannot move the watermark or known last-login time backward.

| Feature | Update policy |
|---|---|
| `login_frequency_30d` | Count streamed logins in the last 30 days once the stream observation interval covers 30 days. |
| `support_tickets_30d` | Count streamed ticket creations in the last 30 days once covered. |
| `payment_failures_90d` | Count streamed failures in the last 90 days once covered. |
| `last_activity_days` | After 30 days of coverage and at least one observed login, use whole days from the latest login to the watermark. |
| `unresolved_tickets`, `api_error_rate`, other features | Retain the existing values. The event payload lacks linked ticket lifecycles and an API request denominator. |

Imported counts stay in place during partial coverage. When coverage is complete, the relevant features come from the stream alone. The operator's observation-start declaration assumes the demo stream covers the period from that point. Windows advance when new events arrive. There is no wall-clock refresh.

## PowerShell

Start the [local Kafka broker](KAFKA_LOCAL_WINDOWS.md) first. Use a demo SQLite database shared by the app and these terminals, with an existing tenant and imported synthetic customers. Set the same `AURA_DATABASE_URL` in each terminal when using a custom demo database.

```powershell
$auraPython = '.\.venv-win\Scripts\python.exe'
& $auraPython -m pip install -r requirements-kafka.txt
& $auraPython -m alembic upgrade head
```

In the worker terminal, start the raw consumer and wait for its assignment log before publishing. A fresh group starts at the tail by default. Keep the same group on restart to resume its committed offsets.

```powershell
& $auraPython -m scripts.run_event_pipeline --bootstrap 127.0.0.1:19092 consume --group aura-review-demo --observation-start 2026-11-01T00:00:00Z --idle-timeout 60
```

In a second terminal, publish a small 35-day window so the 30-day features can update. Use the tenant ID from the demo database. The consumer can continue in its terminal while the relay runs in this one.

```powershell
$auraPython = '.\.venv-win\Scripts\python.exe'
$auraTenant = '<existing demo tenant id>'
& $auraPython -m scripts.publish_behavioural_events --tenant $auraTenant --count 5 --seed 42 --start 2026-11-01T00:00:00Z --days 35 --verify
& $auraPython -m scripts.run_event_pipeline --bootstrap 127.0.0.1:19092 relay --once --batch-size 500
```

Wait until the expected raw records have been accepted before running a single relay pass. To keep polling, omit `--once`. Both workers accept Ctrl+C, and the raw worker also supports `--limit` for a bounded replay check. Re-publishing the same seeded workload exercises duplicate suppression. This task stops at the validated topic. The application workflow is connected in the next task.
