---
title: Authentication
doc_id: PROD-004
department: Engineering / Developer Relations
last_updated: 2025-06-18
---

# Authentication

Quillstack supports two ways to authenticate API calls: **API keys** and **OAuth 2.0**.

## API keys

- Live keys start with `qs_live_`; test keys start with `qs_test_`. Test keys only work against sandbox workspaces and never trigger real connector actions.
- Keys are created under **Settings → Developer → API keys** by a workspace Admin.
- A key is shown **only once** at creation. If it is lost, revoke it and create a new one.
- Each workspace can have at most **25 active API keys**.
- Keys do not expire by default. Admins can set an expiry between 1 and 365 days.
- Keys can be scoped: `workflows:read`, `workflows:write`, `runs:read`, `runs:write`, `admin`.

## OAuth 2.0

Use OAuth when building an app that acts on behalf of other Quillstack users.

- Supported grant: Authorization Code with PKCE.
- Authorization endpoint: `https://auth.quillstack.example/oauth/authorize`
- Token endpoint: `https://auth.quillstack.example/oauth/token`
- **Access tokens expire after 3,600 seconds (1 hour).**
- **Refresh tokens expire after 30 days** of inactivity and are rotated on each use.

## Single sign-on (SSO)

SAML 2.0 SSO is available on Business and Enterprise plans. Supported identity providers include Okta, Microsoft Entra ID and Google Workspace. SCIM user provisioning is available on Enterprise only.

When SSO is enforced, password login is disabled for all members except up to **2 break-glass Admin accounts**.

## Two-factor authentication

All plans support TOTP-based two-factor authentication. Admins on Team plans and above can require 2FA for every member of the workspace.

## Common errors

- `401 unauthorized` with message `key_revoked` — the key was revoked; create a new one.
- `401 unauthorized` with message `token_expired` — refresh the OAuth access token.
- `403 forbidden` with message `insufficient_scope` — the key lacks the scope needed for this endpoint.
