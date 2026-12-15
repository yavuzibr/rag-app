---
title: "Postmortem: Delayed workflow runs and webhooks in eu-central"
doc_id: ENG-INC-2025-0812
incident_id: INC-2025-0812
department: Engineering
date_of_incident: 2025-08-12
severity: SEV-1
status: closed
author: Platform Team
---

# Postmortem — INC-2025-0812

## Summary

On **12 August 2025**, between **09:14 and 12:01 UTC** (2 hours 47 minutes), workflow runs and outbound webhooks in the **eu-central** region were delayed. About **18% of runs** in the region started more than 10 minutes late, and outbound webhooks were delayed by up to 2 hours. **No data was lost**; all queued runs were eventually executed.

## Impact

- Region affected: eu-central only. us-east and ap-southeast were not affected.
- ~1,140 workspaces affected; 63 support tickets opened.
- Monthly uptime for eu-central in August 2025: 99.62%, below the 99.9% Business SLA. Affected Business and Enterprise customers were eligible for service credits (see `policies/service_level_agreement.pdf`).

## Root cause

The mutual-TLS certificate used by the Kafka brokers in eu-central **expired**. Certificate renewal was a manual, calendar-reminder process, and the reminder had been assigned to an engineer who had left the company. Once the certificate expired, `flow-engine` workers and `webhook-dispatcher` could not consume from Kafka, so events piled up.

## Timeline (UTC)

| Time | Event |
|---|---|
| 09:14 | Certificate expires; consumer lag starts to grow |
| 09:31 | Alert "Kafka consumer lag > 50k" fires; on-call engineer paged |
| 09:52 | Incident declared SEV-1; status page updated |
| 10:40 | Root cause identified as expired certificate |
| 11:12 | New certificate issued and rolled out to brokers |
| 11:20 | Consumers reconnect; backlog starts draining |
| 12:01 | Backlog fully drained; incident resolved |

## What went well

- No data loss thanks to Kafka's 7-day retention.
- Status page was updated within 21 minutes of the first alert.

## What went wrong

- Certificate renewal depended on a single person.
- No alert existed for certificates close to expiry.
- It took 69 minutes from the first alert to find the root cause.

## Action items

| # | Action | Owner | Status |
|---|---|---|---|
| 1 | Automate certificate renewal 30 days before expiry for all internal certs | Platform Team | Done (2025-08-29) |
| 2 | Add alert when any certificate is within 14 days of expiry | SRE | Done (2025-08-20) |
| 3 | Add "expired certificate" to the on-call runbook diagnostics | SRE | Done (2025-08-22) |
| 4 | Audit all calendar-based manual operational tasks | Engineering Managers | In progress |
