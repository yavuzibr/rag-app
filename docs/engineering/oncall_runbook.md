---
title: On-Call Runbook
doc_id: ENG-002
department: Engineering
last_updated: 2025-08-22
owner: SRE
confidentiality: internal
---

# On-Call Runbook

## Rotation

- Primary and secondary on-call, weekly rotation starting **Monday 10:00 local time** of the primary engineer.
- On-call engineers receive a stipend of **$500 per on-call week** plus **$100 for each page handled outside working hours**.
- After a night with pages between 00:00 and 06:00, the engineer may start work late the next day.

## Severity levels and response times

| Severity | Definition | Acknowledge within | Status page update |
|---|---|---|---|
| SEV-1 | Region-wide outage or data loss risk | 15 minutes | Within 30 minutes |
| SEV-2 | Major feature degraded for many customers | 30 minutes | Within 1 hour |
| SEV-3 | Minor degradation, workaround exists | 4 business hours | Not required |

If the primary does not acknowledge a SEV-1 page within 15 minutes, it escalates automatically to the secondary, and after **30 minutes** to the Engineering Manager on duty.

## First 10 minutes checklist

1. Acknowledge the page.
2. Open an incident channel named `#inc-YYYYMMDD-short-name`.
3. Check the regional dashboards: API error rate, Kafka consumer lag, Postgres replication lag.
4. Decide severity and, for SEV-1/SEV-2, assign an Incident Commander.

## Common diagnostics

### Kafka consumer lag growing

- Check broker health and consumer group status.
- **Check certificate expiry** on brokers and clients (`make cert-check REGION=<region>`). An expired mTLS certificate caused INC-2025-0812.
- Scale `flow-engine` workers if lag is due to load.

### API 5xx spike

- Check the latest Argo CD deployment; roll back if a deploy happened in the last 60 minutes.
- Check Postgres primary CPU and connection count (limit: 2,000 connections per primary).

### Webhook backlog

- `webhook-dispatcher` lag above 10,000 events for 10 minutes triggers a SEV-2 page.

## After the incident

A postmortem is required for every SEV-1 and SEV-2 incident and must be published within **5 business days**. Postmortems are blameless.
