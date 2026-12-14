---
title: Webhooks
doc_id: PROD-006
department: Engineering / Developer Relations
last_updated: 2025-04-02
---

# Webhooks

Quillstack uses webhooks in two directions:

- **Inbound webhooks** trigger a workflow when an external system sends an HTTP POST to a unique URL.
- **Outbound webhooks** notify your systems about events such as `run.succeeded`, `run.failed` and `workflow.updated`.

## Inbound webhooks

Each workflow with a webhook trigger gets a URL like:

```
https://hooks.quillstack.example/w/{workspace_id}/{trigger_token}
```

- Maximum payload size: **5 MB**.
- Quillstack replies `202 Accepted` as soon as the payload is queued.
- You can rotate the `trigger_token` at any time; the old URL stops working immediately.

## Outbound webhooks

### Signature verification

Every outbound request includes an `X-Quill-Signature` header. It is an **HMAC-SHA256** of the raw request body, using your endpoint's signing secret, hex-encoded.

```python
import hmac, hashlib

def verify(secret: str, body: bytes, signature: str) -> bool:
    expected = hmac.new(secret.encode(), body, hashlib.sha256).hexdigest()
    return hmac.compare_digest(expected, signature)
```

Also check the `X-Quill-Timestamp` header and reject requests older than 5 minutes to prevent replay attacks.

### Delivery and retries

- Your endpoint must respond with a 2xx status within **10 seconds**.
- Failed deliveries are retried **5 times** with this schedule: after 1 minute, 5 minutes, 30 minutes, 2 hours and 12 hours.
- After the final failure, the event is marked `failed` and shown under **Settings → Webhooks → Delivery log** for 7 days.
- If an endpoint fails every delivery for 3 consecutive days, it is automatically disabled and workspace Admins receive an email.

### Event ordering

Events are delivered at least once and **ordering is not guaranteed**. Use the `event_id` field to deduplicate.
