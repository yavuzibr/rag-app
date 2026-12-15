---
title: Q1 2026 Roadmap Planning — Meeting Notes
doc_id: MTG-2025-1104
department: Product
meeting_date: 2025-11-04
attendees: [Head of Product, VP Engineering, Head of Customer Success, Product Managers (Core, AI, Integrations)]
confidentiality: internal
---

# Q1 2026 Roadmap Planning — 4 November 2025

## Context

- Q3 2025 churn was highest among Starter workspaces that hit the 5,000 task-run limit and had their workflows paused.
- AI Step usage grew 3.4x since GA (release 4.3); 31% of Business workspaces use it.
- Top requested features from support tickets: Git sync for workflows, more granular RBAC, and an EU-hosted AI model option.

## Decisions

1. **Starter overage**: Starting Q1 2026, Starter workspaces will get a one-time "grace" of 1,000 extra runs per month before pausing. *(Decision made; pricing page will be updated when it ships. Until then, current behavior applies.)*
2. **Git sync** (two-way sync of YAML workflows with GitHub/GitLab) is the #1 priority for the Core team in Q1 2026. Target: beta by end of February 2026.
3. **Custom roles (RBAC)**: moved to Q2 2026 because of dependencies on the new permissions service.
4. **EU-hosted model for AI Step**: AI team will evaluate two providers; decision due 15 December 2025.
5. **API v1 shutdown** stays on 31 March 2026. Customer Success will contact the ~210 workspaces still calling v1.

## Not decided / open questions

- Whether to raise the Team plan price in 2026. Needs more data; revisit in January.
- Whether ap-southeast should get a second availability zone pair.

## Action items

| Owner | Action | Due |
|---|---|---|
| PM Core | Write Git sync spec | 2025-11-21 |
| PM AI | Provider evaluation for EU model | 2025-12-15 |
| Head of CS | Outreach plan for v1 API users | 2025-11-14 |
| Pricing team | Model impact of Starter grace runs | 2025-11-28 |
