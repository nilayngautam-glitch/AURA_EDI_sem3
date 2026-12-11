# Behavioural events and raw-topic demo

## Wire contract

Each JSON record includes `schema_version` (string `"1"`), `event_id` (UUIDv5), `tenant_id`, `customer_id` (the external ID scoped to the tenant), `event_type`, `timestamp` (ISO 8601, normalized to UTC), `sequence_id` (non-negative integer), `source` (`aura.nhpp`), and a `payload` with a model feature reference. The producer sends the UTF-8 key `tenant_id:customer_id`.

| Event type | Payload feature |
|---|---|
| `login` | `login_frequency_30d` |
| `payment_failure` | `payment_failures_90d` |
| `support_ticket_created` | `support_tickets_30d` |
| `support_ticket_resolved` | `unresolved_tickets` |
| `api_error` | `api_error_rate` |

The identity is UUIDv5 with namespace `c1146638-94a5-41f4-892e-3e3154deab05`. The UTF-8 name is a compact JSON array `[tenant_id,customer_id,event_type,utc_timestamp,sequence_id]` with no ASCII escaping of Unicode. The identity timestamp always has six fractional digits and a trailing `Z`. Each customer and event-type stream numbers accepted arrivals from zero. Distinct arrivals at a common rounded timestamp can be distinguished by their sequence. Validation recomputes the identity and checks the type-to-feature mapping. A payload references a feature without prescribing an update. Resolution events are synthetic signals without a ticket lifecycle, and an API error count alone cannot determine an error rate.

## Generation

For each customer and event type, the daily rate is `lambda(t) = mean * (1 + 0.65 * cos(2*pi*(UTC_hour(t) - peak_hour)/24))`. Existing numeric customer features scale the mean within a bounded range. Candidate interarrival times are exponentially distributed at a constant upper rate `1.65 * mean`. Each candidate is independently accepted with probability `lambda(t)/(1.65 * mean)`. This thinning process yields an NHPP over the half-open observation interval. The CLI reads customer rows in batches and emits events in time order within each customer's stream. At the same seed, start, profiles and input features, replay reproduces the events. Across different customers the CLI does not globally sort timestamps.

## Windows PowerShell demo

Run from the repository root with the native Windows venv. Start Kafka using the [local Kafka runbook](KAFKA_LOCAL_WINDOWS.md) and use the same `AURA_DATABASE_URL` as the application. For the default local SQLite database, leave that setting unset. Supply the tenant ID of an existing demo tenant with the synthetic customer dataset imported.

```powershell
$auraPython = '.\.venv-win\Scripts\python.exe'
& $auraPython -m pip install -r requirements-kafka.txt
$auraTenant = '<existing demo tenant id>'
$auraDemo = @('--tenant', $auraTenant, '--count', '5', '--seed', '42',
              '--start', '2026-12-01T00:00:00Z', '--days', '7',
              '--bootstrap', '127.0.0.1:19092')
& $auraPython -m scripts.publish_behavioural_events @auraDemo --dry-run
& $auraPython -m scripts.publish_behavioural_events @auraDemo --verify
```

Replace `--count 5` with `--customer CUSTOMER_ID` for one customer. Use `--count 12000 --days 30` for the report configuration when that tenant has enough customers. Omit `--verify` for large workloads so publication need not retain acknowledgement offsets. The broker and topic can be set with `--bootstrap` and `--topic` or the `AURA_KAFKA_BOOTSTRAP` and `AURA_KAFKA_RAW_TOPIC` environment variables. The default topic is `aura.events.raw`.

`--dry-run` reads customer rows and prints a preview and generated count. `--verify` uses a fresh group with commits disabled, reads acknowledged offsets, and checks event IDs, envelope validity and keys. Re-running publication appends records with the same identities. Application-level replay suppression is the next integration step.
