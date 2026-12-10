# AURA college review demo

Use Windows, the native Python 3.14 environment, and the recovered artifacts under `ml/artifacts`. Install the existing Windows lock and `requirements-kafka.txt` in `.venv-win` if needed. The launcher can also use the existing native audit venv or an explicit `-Python` path. An existing Kafka broker on `127.0.0.1:19092` is reused. If it is down, the launcher can start native Kafka from the existing portable Java and Kafka directories. Supply `-JavaHome` and `-KafkaHome` if those folders have moved. See [Windows Kafka prerequisites](docs/KAFKA_LOCAL_WINDOWS.md).

## Start and sign in

From the repository root in PowerShell:

```powershell
powershell.exe -NoProfile -ExecutionPolicy Bypass -File scripts/start_demo.ps1
powershell.exe -NoProfile -ExecutionPolicy Bypass -File scripts/demo_status.ps1
```

The default UI is **http://127.0.0.1:8501**. Add `-OpenBrowser` to the start command to open it after readiness. The profile uses `.runtime/demo/college/` for its own SQLite database, LangGraph checkpoints, process state and logs. The original application database is separate. Startup creates the demo owner and imports the supplied synthetic dataset once, using the existing API. Start the same profile again to reuse running services and the same tenant.

The owner email is `aura-college@example.test`. The launcher creates a random owner password encrypted to your Windows account in `.runtime/demo/college/owner.credential.xml`. To sign in privately, copy it from your own PowerShell session, paste it in AURA, and clear the clipboard:

```powershell
$cred = Import-Clixml .runtime/demo/college/owner.credential.xml
$cred.GetNetworkCredential().Password | Set-Clipboard
# Paste into the local AURA password field. Then clear the clipboard.
Set-Clipboard -Value ''
```

## Run the review

```powershell
powershell.exe -NoProfile -ExecutionPolicy Bypass -File scripts/run_demo.ps1
```

1. **Overview** shows broker reachability separately from persisted ingestion, publication and analysis activity. Select **Refresh event data** after the workload. The command prints the actual broker acknowledgements, ledger, outbox, receipt counts, updated prediction, and ranking.
2. **Customers → Customer profile** for `CUST_04562`. Select **Kafka ledger**, open **Streaming feature coverage**, and select the **Event-triggered** run. Show its trigger IDs, persisted model prediction and agent output. **Causal explorer → Kafka ledger → Load descriptive graph** shows event-to-feature links.
3. **Retention center → Review evidence and score** shows the persisted MCIA rank, raw criteria, normalized values, weights, signed contributions and evidence. Confirm the checkbox and select **Approve and simulate** on one recommendation. Select **Reject** on a different recommendation.
4. **History & activity → Simulations & outcomes** shows the simulated execution. **Audit activity** shows recorded actions. In **Analysis runs**, filter for **Event-triggered** and inspect the recorded decisions and workflow.

## Repeat, fallback, and shutdown

- Run `run_demo.ps1 -Replay` to resend the last batch with the same features, seed, time window and UUIDv5 IDs. It waits for raw offsets to commit. The original ledger and analysis are reused.
- Finish reviewing every recommendation on the current analysis before starting a new workload for the same customer. Run `run_demo.ps1` again for a distinct synthetic observation window. It advances from the prior window and checks current model risk and action eligibility. Use `-Customer` to select another imported synthetic customer. Retrying an incomplete batch uses `-Replay`.
- If Kafka is unavailable, stop the profile and restart it with `start_demo.ps1 -ManualOnly`. Sign in, open **Customers → Customer profile**, and choose **Run five-agent analysis**. Use another customer if the first still has an event-driven review pending. The manual workflow uses a labeled simulated timeline and the same fitted model, MCIA review and human approval path.
- Start and shutdown preserve data. If a port is occupied, stop your previous demo or choose unused `-ApiPort` and `-UiPort` values. If Kafka is unreachable, use the portable paths or switch to manual-only. For processing failures, run `demo_status.ps1` and inspect the supervisor and service logs. Restarting creates a new API signing key, so sign in again.

```powershell
powershell.exe -NoProfile -ExecutionPolicy Bypass -File scripts/stop_demo.ps1
```

The supervisor lets its workers finish in-flight operations, then stops its child processes. An existing broker is left running. If an owned child ignores the stop signal, the supervisor terminates that child and reports the fallback. Runtime databases, credentials, Kafka data and logs are retained.

This is a single-machine prototype. The dataset and events are synthetic, MCIA is heuristic, and all executions are simulated. Kafka delivery is at least once. Browser automation could not complete the authenticated visual pass, so use the [page-by-page checklist](docs/FRONTEND_REVIEW.md) once before presenting.
