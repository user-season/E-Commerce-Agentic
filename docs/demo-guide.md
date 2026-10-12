# Demo Guide

## Start

```powershell
docker compose up --build
```

Open:

- UI: `http://localhost:5173`
- Prometheus: `http://localhost:9090`
- Grafana: `http://localhost:3000`
- Agent: `http://localhost:8010/health`
- Model: `http://localhost:8000/health`

## Suggested Demo Flow

1. Open the UI and wait until Producer, Model, Agent, and Prometheus are online.
2. Keep the `Live Demo` tab open for the main story.
3. Click `Normal` and let the counters move for 30-60 seconds.
4. Click `Payment spike`.
5. Watch failure rate, timeline, failed payment methods, and live events change.
6. Click `Analyze` to generate an incident report.
7. Review `Latest Incident` and explain the evidence, suspected cause, and recommendation.
8. Click `Bad data` and show invalid events grouped by error type.
9. Click `Duplicates` and show how duplicate events are ignored by the clean table but counted as data-quality errors.
10. Click `Reset` before starting a fresh run.

## Terminal Shortcuts

Change scenario without the UI:

```powershell
Invoke-RestMethod -Method Post -Uri http://localhost:8010/demo/scenario -ContentType "application/json" -Body '{"mode":"payment_failure"}'
Invoke-RestMethod -Method Post -Uri http://localhost:8010/demo/scenario -ContentType "application/json" -Body '{"mode":"invalid_data"}'
Invoke-RestMethod -Method Post -Uri http://localhost:8010/demo/scenario -ContentType "application/json" -Body '{"mode":"late_event"}'
Invoke-RestMethod -Method Post -Uri http://localhost:8010/demo/scenario -ContentType "application/json" -Body '{"mode":"duplicate_event"}'
Invoke-RestMethod -Method Post -Uri http://localhost:8010/demo/scenario -ContentType "application/json" -Body '{"mode":"normal"}'
```

Operations and data quality checks:

```powershell
Invoke-RestMethod http://localhost:8010/operations/overview
Invoke-RestMethod http://localhost:8010/quality/summary
```

Reset demo data:

```powershell
Invoke-RestMethod -Method Post -Uri http://localhost:8010/demo/reset
```
