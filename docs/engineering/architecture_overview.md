---
title: Platform Architecture Overview
doc_id: ENG-001
department: Engineering
last_updated: 2025-10-01
owner: Platform Team
confidentiality: internal
---

# Platform Architecture Overview

## High-level components

| Service | Language | Responsibility |
|---|---|---|
| `api-gateway` | Go | Authentication, rate limiting, request routing |
| `flow-engine` | Go | Executes workflow steps, manages run state |
| `scheduler` | Go | Cron and delayed triggers |
| `connector-hub` | TypeScript (Node.js 20) | Runs the 240+ third-party connectors in sandboxes |
| `ai-gateway` | Python 3.12 | Routes AI Step calls to model providers, enforces token limits and budget caps |
| `webhook-dispatcher` | Go | Delivers outbound webhooks and handles retries |
| `web-app` | TypeScript (React) | Visual builder and admin UI |

## Data stores

- **PostgreSQL 16** — workflows, users, billing. One primary + two replicas per region.
- **Apache Kafka** — the run event bus between `flow-engine`, `webhook-dispatcher` and the log pipeline. 7-day topic retention.
- **Redis 7** — rate-limit counters, idempotency keys (24-hour TTL), session cache.
- **Object storage (S3-compatible)** — run logs and step payloads larger than 256 KB.

## Request flow for a run

1. Client calls `POST /v2/workflows/{id}/runs` → `api-gateway` authenticates and checks the rate limit in Redis.
2. `flow-engine` writes the run to Postgres with status `queued` and publishes a `run.created` event to Kafka.
3. Worker pods pick up the run, execute steps (calling `connector-hub` or `ai-gateway` when needed) and emit step events.
4. `webhook-dispatcher` consumes `run.succeeded` / `run.failed` events and sends outbound webhooks.

## Regions and isolation

Each region (`us-east`, `eu-central`, `ap-southeast`) is a fully independent deployment. Customer data never leaves its region except when an Enterprise customer buys multi-region replication.

## Infrastructure

- Kubernetes (managed), one cluster per region, 3 availability zones each.
- Infrastructure as code with Terraform; deployments via Argo CD.
- Internal service-to-service traffic uses mutual TLS with certificates issued by an internal CA. **Certificates are valid for 90 days and are auto-renewed 30 days before expiry** (renewal automation was added after incident INC-2025-0812).
- Target recovery objectives: **RPO 15 minutes, RTO 4 hours.**
