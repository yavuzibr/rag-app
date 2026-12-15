---
title: Quillstack Flows — Product Overview
doc_id: PROD-001
department: Product
last_updated: 2025-11-20
owner: Product Marketing
---

# Quillstack Flows — Product Overview

Quillstack Inc. (founded 2019, headquartered in Austin, Texas) builds **Quillstack Flows**, a cloud workflow automation platform for operations, finance and engineering teams. Customers design workflows visually or in YAML, connect them to third-party apps, and run them on Quillstack's managed infrastructure.

## Core concepts

| Concept | Description |
|---|---|
| **Workflow** | A directed graph of steps triggered by an event, a schedule or an API call. |
| **Step** | A single unit of work: an HTTP call, a data transform, a connector action, a branch, or an AI Step. |
| **Task run** | One execution of one step. A workflow with 6 steps that runs once consumes 6 task runs. |
| **Connector** | A pre-built integration (e.g. Salesforce, Slack, Postgres). 240+ connectors are available as of v4.4. |
| **Workspace** | The top-level container for users, workflows, secrets and billing. |

## Key capabilities

- **Visual builder and YAML mode** — every workflow can be exported to YAML and version-controlled in Git.
- **AI Step** — call a large language model inside a workflow to classify, extract or summarize data. Released as beta in v4.2 and generally available (GA) since v4.3. AI Step usage is billed separately at **$0.002 per 1,000 tokens** on top of the plan price.
- **Webhooks** — trigger workflows from external systems and send signed outbound events (see `webhooks.md`).
- **Secrets vault** — credentials are stored encrypted and never shown again after creation.
- **Data residency** — workspaces can be hosted in one of three regions:
  - `us-east` (Virginia, USA) — default
  - `eu-central` (Frankfurt, Germany)
  - `ap-southeast` (Singapore) — added in v4.2
- **Audit logs** — available on Business and Enterprise plans.

## Who uses Quillstack

Quillstack serves roughly 4,800 paying workspaces. The largest segments are mid-market SaaS companies (41%), financial services (22%) and e-commerce (17%).

## Related documents

- Pricing and plan limits: `pricing_and_plans.md`
- API usage: `api_reference.md`, `rate_limits.md`
- Service levels: `policies/service_level_agreement.pdf`
