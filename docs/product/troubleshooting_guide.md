---
title: Troubleshooting Guide
doc_id: PROD-007
department: Customer Support
last_updated: 2025-11-20
---

# Troubleshooting Guide

## A workflow is stuck in `queued`

1. Check whether the workspace has used its monthly task-run allowance. On Starter, workflows are paused once the allowance is used up (see `pricing_and_plans.md`).
2. Check the status page for incidents in your region.
3. If a run stays `queued` for more than 15 minutes with no incident reported, open a ticket with the `run_id`.

## Webhook deliveries are failing

- Confirm your endpoint answers within 10 seconds. Long processing should be done asynchronously.
- Verify that you compute the HMAC over the **raw** body, not a re-serialized JSON object. Re-serializing changes whitespace and breaks the signature.
- Check the delivery log under **Settings → Webhooks**.

## `401 unauthorized` errors

- `key_revoked`: the API key was revoked by an Admin.
- `token_expired`: OAuth access tokens last 1 hour; use the refresh token.
- Using a `qs_test_` key against a production workspace also returns 401.

## `429 rate_limited` errors

Limits are per workspace, so several scripts sharing one workspace share one budget. Respect `Retry-After`. See `rate_limits.md`.

## AI Step returns `context_length_exceeded`

The AI Step accepts at most **32,000 input tokens** per call. Split large documents with the built-in "Chunk text" step before sending them to the AI Step.

## Connector authentication expired

Most OAuth-based connectors (e.g. Salesforce, HubSpot) need re-authorization if the user who connected them leaves the company or changes their password. Re-connect under **Connections** and choose "Reconnect".

## SSO login loop

Usually caused by a clock skew of more than 3 minutes on the identity provider, or by an incorrect ACS URL. The correct ACS URL is `https://auth.quillstack.example/saml/{workspace_id}/acs`.
