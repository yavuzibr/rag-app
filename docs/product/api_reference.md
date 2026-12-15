---
title: REST API Reference (v2)
doc_id: PROD-003
department: Engineering / Developer Relations
last_updated: 2025-09-10
api_version: v2
---

# Quillstack REST API Reference (v2)

Base URLs depend on the workspace region:

| Region | Base URL |
|---|---|
| us-east | `https://api.quillstack.example/v2` |
| eu-central | `https://eu.api.quillstack.example/v2` |
| ap-southeast | `https://ap.api.quillstack.example/v2` |

All requests and responses use JSON. Timestamps are ISO 8601 in UTC.

## Authentication

Send an API key or OAuth access token in the `Authorization` header:

```http
Authorization: Bearer qs_live_8f2c...
```

See `authentication.md` for key types and OAuth flows.

## Endpoints

### Workflows

| Method | Path | Description |
|---|---|---|
| GET | `/workflows` | List workflows. Supports `?status=active|paused` and pagination. |
| POST | `/workflows` | Create a workflow from a YAML or JSON definition. |
| GET | `/workflows/{workflow_id}` | Get one workflow. |
| PATCH | `/workflows/{workflow_id}` | Update name, description, or status. |
| DELETE | `/workflows/{workflow_id}` | Delete a workflow. Run history is kept per the retention policy. |

### Runs

| Method | Path | Description |
|---|---|---|
| POST | `/workflows/{workflow_id}/runs` | Start a run. Body: `{"input": {...}, "idempotency_key": "..."}` |
| GET | `/runs/{run_id}` | Get run status: `queued`, `running`, `succeeded`, `failed`, `cancelled`. |
| POST | `/runs/{run_id}/cancel` | Cancel a queued or running run. |
| GET | `/runs/{run_id}/logs` | Get step-level logs for the run. |

### Example: start a run

```bash
curl -X POST https://api.quillstack.example/v2/workflows/wf_91aZ/runs \
  -H "Authorization: Bearer qs_live_..." \
  -H "Content-Type: application/json" \
  -d '{"input": {"invoice_id": "INV-2231"}, "idempotency_key": "inv-2231-001"}'
```

Response `202 Accepted`:

```json
{"run_id": "run_7Hq2kP", "status": "queued", "created_at": "2025-10-02T08:14:22Z"}
```

## Pagination

List endpoints use cursor pagination. The default page size is 50 and the maximum is 200 (`?limit=200`). The response includes `next_cursor`; pass it as `?cursor=` to get the next page.

## Idempotency

`POST` requests accept an `idempotency_key`. Keys are remembered for **24 hours**. Sending the same key again within that window returns the original response instead of starting a new run.

## Errors

| HTTP status | Code | Meaning |
|---|---|---|
| 400 | `invalid_request` | Malformed body or parameter. |
| 401 | `unauthorized` | Missing or invalid credentials. |
| 403 | `forbidden` | Credentials valid but lacking permission (scope). |
| 404 | `not_found` | Resource does not exist in this workspace. |
| 409 | `conflict` | Idempotency key reused with a different body. |
| 429 | `rate_limited` | Too many requests. See `rate_limits.md`. |
| 500 | `internal_error` | Unexpected server error. Safe to retry with backoff. |

## API v1 deprecation

The legacy v1 API (`/v1/...`) was deprecated in release 4.3 (10 September 2025). **v1 will be shut down on 31 March 2026.** After that date, v1 calls return `410 Gone`. Migration notes are in `release_notes.json` under version 4.3.
