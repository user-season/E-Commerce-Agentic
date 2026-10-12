# Incident Runbook

## payment_failure_rate_high

### Symptoms

Payment failure rate is higher than the configured threshold.

### Investigation

1. Check payment failure rate.
2. Check payment methods with the highest failure count.
3. Check payment gateway availability.
4. Check callback errors.
5. Check recent deployment.

### Remediation

- Check payment provider status.
- Check gateway credentials.
- Check callback endpoint.
- Roll back the latest deployment if the incident started immediately after deployment.
- Contact payment provider if gateway failure is confirmed.

---

## invalid_event_rate_high

### Symptoms

Large number of invalid transaction events.

### Investigation

1. Check invalid event types.
2. Check producer logs.
3. Check recent schema changes.
4. Check Kafka producer version.

### Remediation

- Validate producer schema.
- Roll back incompatible producer changes.
- Quarantine invalid events.
- Deploy a compatible schema.

---

## high_risk_prediction_rate_high

### Symptoms

High-risk prediction rate increases unexpectedly.

### Investigation

1. Compare prediction rate with actual payment failures.
2. Check model score distribution.
3. Check feature distribution.
4. Check for data drift.
5. Check recent model deployment.

### Remediation

- Investigate data drift.
- Compare with previous model version.
- Roll back model if necessary.
- Retrain model when sufficient evidence exists.