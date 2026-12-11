# Streamlit review checklist

Use the demo database and authenticated local app. A walkthrough with Kafka evidence needs at least one completed pass through raw ingestion, the outbox relay and the validated analysis worker. Follow [the event analysis runbook](EVENT_ANALYSIS.md) to prepare the tenant and customer. Keep the API and analysis worker on the same graph checkpoint file.

Use the [automated demo launcher](../DEMO_GUIDE.md) for the college review. If you run the API and UI individually, launch them from the repository root in separate PowerShell terminals. Use the demo database and checkpoint settings in the API terminal.

```powershell
# API terminal
.\.venv-win\Scripts\python.exe -m uvicorn backend.main:app --host 127.0.0.1 --port 8000

# Streamlit terminal
$env:AURA_API_URL = 'http://127.0.0.1:8000'
.\.venv-win\Scripts\python.exe -m streamlit run frontend/app.py --server.address 127.0.0.1 --server.port 8501
```

Open `http://127.0.0.1:8501` in a browser.

1. Sign in as the demo owner or an authorized reviewer. In **Overview**, check **Event pipeline**. Use **Refresh event data** after publication or enable the 15-second panel refresh. Confirm that accepted events, outbox publication, validated receipts and analysis activity reflect persisted records. Kafka connectivity is a separate broker metadata check.
2. In **Customers**, select the seeded customer and open **Customer profile**. Choose **Kafka ledger** for the newest persisted events, then switch to **Manual simulation** and verify the different provenance label. Expand **Streaming feature coverage** to check which values have a full observation window. **Prediction history** should show a change only after two model results have been stored.
3. Select the **Event-triggered** analysis run. Check the trigger IDs, persisted agent stages and evidence. The **Run five-agent analysis** button remains available for a separate manual run.
4. In **Causal explorer**, select the same customer and **Kafka ledger**, then select **Load descriptive graph**. Check the source and event IDs. Switch to **Manual simulation** and reload to compare the descriptive graph.
5. In **Retention center**, expand **Review evidence and score**. Check the stored rank, utility, signed criterion contributions, cost and turnaround units, and supporting features. Legacy recommendations issued before score breakdowns were stored should display the historical score and an explanatory caption.
6. In a disposable demo tenant, confirm the review checkbox and approve one recommendation to record a simulated execution. Reject another recommendation. Verify execution and reviewer decisions in **History & activity**. Use the **Analysis origin** filter to compare manual and event-triggered runs.

## Read endpoints and metric sources

| View | Sources |
|---|---|
| Overview event pipeline | `GET /api/dashboard/events` counts tenant Kafka ledger rows and distinct customers, linked outbox rows and validated receipts, customers with unassigned eligible receipts, completed event analyses, pending recommendations and simulated executions. Persisted row timestamps show the latest activity. |
| Customer profile | `GET /api/customers/{id}/events?source=kafka` reads the tenant-scoped ledger and observation watermark. `GET /api/customers/{id}/predictions` reads stored predictions. |
| Workflow and History | `GET /api/analysis` supports customer and origin filters. Analysis detail includes run origin, stored agent executions and reviewer decisions. |
| Review and graph | Recommendations use persisted MCIA and the run prediction when available. `GET /api/customers/{id}/graph?source=kafka` builds a descriptive graph from the latest 30 customer ledger events. |

Worker uptime, DLQ volume, duplicate volume and consumer failures are outside the persisted tenant metrics.
