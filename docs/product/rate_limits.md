---
title: API Rate Limits
doc_id: PROD-005
department: Engineering / Developer Relations
last_updated: 2025-09-10
api_version: v2
---

# API Rate Limits (API v2)

Rate limits are applied **per workspace**, not per API key, using a token-bucket algorithm.

| Plan | Sustained limit | Burst (max requests in any 10 seconds) |
|---|---|---|
| Starter | 60 requests / minute | 20 |
| Team | 300 requests / minute | 60 |
| Business | 1,000 requests / minute | 200 |
| Enterprise | 5,000 requests / minute (default, can be raised) | 1,000 |

> Note: The legacy v1 API used a flat limit of 100 requests per minute for every plan. That limit no longer applies to v2.

## Response headers

Every response includes:

- `X-Quill-RateLimit-Limit` — the sustained limit for your plan
- `X-Quill-RateLimit-Remaining` — requests left in the current window
- `X-Quill-RateLimit-Reset` — Unix timestamp when the window resets

## When you hit the limit

The API returns `429 rate_limited` with a `Retry-After` header (in seconds). Recommended client behavior:

1. Wait for the number of seconds in `Retry-After`.
2. Retry with exponential backoff and jitter (e.g. 1s, 2s, 4s, max 60s).
3. Do not retry more than 5 times for the same request.

## Separate limits

- **Run starts**: in addition to the request limit, each workflow can start at most 50 runs per second.
- **Log downloads** (`GET /runs/{id}/logs`): 30 requests per minute on all plans.
