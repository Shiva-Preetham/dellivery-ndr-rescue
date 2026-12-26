# Execution roadmap · 25 December 2026

## Baseline audit

At the Phase 4 request, main and origin/main matched 48c5757. The only advertised remote branch was main with no tags. The nine genuine commits were 19b50fc (TMS), 298b979 (data), 74fb819 (recovery), 3e4f176 (languages), 632d534 (ops), e9905ce (stack), 93fb009 (overview), 383265d (discovery) and 48c5757 (schema). The API contract followed at d634d10 before the Phase 5 instruction. No app, tests, runtime manifests, CI or deployment existed then. The original Phase 1 audit stays private and untracked. The six Phase 2 reports remain under docs/phase-2. Phase 3 was still being written when implementation was requested. No independent approval or acceptance result is inferred.

**Reconciliation.** The four-language rubric remains unchanged. Telugu is an additional product language. Phase 2's provider is a candidate subject to access. A local model should keep classification usable without sending untrusted free text to a provider. Active operations, consent and read-back take precedence over framework or table count. The CLI finds several Python installations, so always use the locked project environment. PostgreSQL 18 responded locally, Docker did not. Use a dedicated dev and test database, never repurpose an unrelated cluster.

## Direction of dependencies

```mermaid
flowchart LR
  Config --> Storage
  Storage --> History
  Storage --> Budget
  Budget --> TMS
  TMS --> Operations
  History --> Operations
  Rules --> Operations
  Language --> Dialogue
  Operations --> Dialogue
  History --> Dialogue
  Dialogue --> Routes
  Dialogue --> Jobs
  History --> Reports
  Reports --> Routes
  Routes --> Browser
  Jobs --> Release
  Browser --> Release
```

Arrows indicate prerequisites. Routes accept typed inputs and bind scope. Domain services own state changes. Only the adapter knows HTTP details. Only the operation service may submit shipment mutations. The classifier yields evidence for policy, never side effects. Reports consume persisted facts. App startup wires dependencies. Keep route imports out of services and ORM code out of language interpretation.

## Testable milestones

All work belongs to the solo participant. Priorities, time ranges and order are planning decisions. A milestone closes only after the named tests pass, findings are recorded and the corresponding diff is reviewed. Stop on any release blocker in the last column.

| Task | Objective and files | Depends on | Steps | Acceptance tests and expected output | Failure condition |
|---|---|---|---|---|---|
| 0 · P0 | Runtime, database, app/config.py, app/db.py, migrations | None | Lock Python, isolate credentials, migrate two empty databases | Clean upgrade, unique tenant keys, encrypted storage and rollback check | Plaintext state, unsafe test target or failed migration |
| 1 · P0 | TMS adapter, app/tms.py | 0 | Implement scoped lookup, paging, quotas, jitter, typed failures | Mock transport covers page end, timeout, 429, 500 and credential handling. Owned sandbox lookup matches | Silent fallback, unlimited calls or unsafe POST retry |
| 2 · P0 | Operation ledger, app/operations.py | 1 | Freeze intent, serialize, dispatch, verify and reconcile | Real PostgreSQL plus lost response, repeat, conflict and concurrency tests show one effect | Success without read-back, new retry key |
| 3 · P0 | Deterministic rules and conversation, app/policy.py, app/dialogue.py | 0, 2 | Parse values, ask missing fields, confirm and handle STOP | Five scenarios and negative cases, no unauthorized write | Stale consent, invalid booking, unwanted contact |
| 4 · P0 | Language and grading, app/language.py and API routes | 3 | Mask data, infer intent, localize and retain context. Bind both hooks | Four official languages plus Telugu, fresh-key HTTP round trip | Wrong tenant, unvalidated fields or promises |
| 5 · P0 | Customer UI, templates, static and session endpoints | 4 | Expose chat, choices, revision, support, opt-out | Mobile and desktop sessions with timestamps, errors, no stale confirmation | Wrong case or inaccessible chat |
| 6 · P0 | Ops, jobs, timeline and metrics | 3–5 | Poll, schedule, claim, reply and reconcile counts | Concurrent claim, one reminder, zero contact after STOP, deadline queue and metrics checks | Duplicate owner or misleading counts |
| 7 · P0 | Delivery readiness, tests and docs | 0–6 | Exercise sandbox, restart, incognito, verify install and history | Evidence tied to revision, deployment checked before release | Any missing mandatory live path or leaked credential |

**First engineering proof.** Establish milestone 0 as a prerequisite and demonstrate a tenant-specific non-delivery report and its authoritative shipment through milestone 1. Fail closed on a different tenant, respect the last page and show bounded retry and quota behavior before permitting writes.

## Schedule

At 11:40 IST on 25 December there are 36 h 19 min to the internal cutoff and 60 h 19 min to the dashboard deadline. Calendar time includes sleep and review. Estimate 20–28 focused hours with an existing database and available provider, subject to actual progress.

- 25 Dec afternoon and evening, 7–9 hours. Migrate, test adapter and operation ledger, prove one booking with reply loss. Integration and write-back jointly carry 30 project points.
- 26 Dec morning and afternoon, 7–9 hours. Finish five workflows, localizations, isolation, safety, chat and takeover. Agent, desk and safety carry 45 points. Get a smoke deployment early if the owner has approved a host.
- 26 Dec evening, 3–5 hours. Complete desk metrics, run external checks, discovery review and engineering documentation (25 points combined). Target readiness by 23:59 IST. This is aggressive.
- 27 Dec, 3–5 hours plus contingency. Re-test a clean checkout and deployment, resolve defects, verify actual URLs, rehearse one incident and AI judgment for the independent walkthrough. Aim to leave several hours before the 23:59 IST portal cutoff.

Drop voice, CSV, elaborate brand management and styling extras first. If the remote model is unreliable, keep safe local classification and explicit controls. If uncertain about a write, show review and never invent a completion. Missing live functionality must be disclosed. The dashboard locks links on submission. No submission or paid resources are part of the local engineering workflow.

## Implementation tracker · 26 December 2026

The participant owns each item and must review AI-assisted work. Status below records engineering evidence only. The projected schedule above is historical. At 14:44 IST about 33 hours 15 minutes remained to the signed-in deadline and 9 hours 15 minutes to the internal cutoff. Prioritize independent review, one hosted retest and an approved deployment. Allow 2–3 focused hours for setup and review, 2–4 hours for host setup if approved, 1–2 hours for smoke tests and at least 3 hours next day for defects and submission review. An upstream outage may exceed this buffer.

| Task | Priority | Owner | Status | Dependency | Verification evidence |
|---|---|---|---|---|---|
| Discovery and designs | P0 | Participant | Drafted | Actual assignment | discovery.md, ARCHITECTURE.md and diagrams |
| Runtime and schema | P0 | Participant | Local checks passed | PostgreSQL | 72d1547, migrations and drift check |
| Transport and quota | P0 | Participant | Live reads passed, hosted POST retest blocked | Demo tenant | 2a1e5e6, 6579911, test_tms |
| Durable intent | P0 | Participant | Local race and late read passed | Transport | 076624c, daeb6a1, test_operations |
| Five journeys and localization | P0 | Participant | Offline regression passed | Intent and policy | fde8ece, 00ab7fc, test_pilot |
| Grading and session guards | P0 | Participant | Tested locally | Case service | eacffeb, 574ec6a, test_api |
| Chat and slot picker | P0 | Participant | Chrome tests passed | Session API | 282db55, test_browser |
| Operations and deadlines | P0 | Participant | Two-session Chrome test passed | Desk API | b154052, test_browser, test_desk |
| Hosted verification | P0 | Participant | Passed (Phase 7) | Hosted TMS writes | 25 Dec six cases, 26 Dec HTTP 500 incident, then [Phase 7](phase-7.md) recovery passed on new shipments |
| Public deployment and walkthrough | P0 | Participant | Live on Render Free; submission and walkthrough open | Final review, portal attestation | [Live deployment](phase-7.md) verified over HTTPS; no submission claimed |

## Directory responsibilities

| Path | Responsibility |
|---|---|
| app/main.py, app/api.py | Application lifecycle, typed schemas, security middleware, browser and grading endpoints |
| app/config.py, app/db.py | Settings, authenticated encryption, ORM, unit of work, ordered audit |
| migrations/versions | Reviewable PostgreSQL schema history under Alembic |
| app/tms.py, app/operations.py | Fixed-host integration, quotas, persistent commands, leases and reconciliation |
| app/language.py, app/policy.py, app/dialogue.py | Advisory intent, five-language copy, deterministic extraction, consent and conversational state |
| app/desk.py | Feed, follow-ups, ownership, reports and metrics |
| app/templates, app/static | HTML shell, customer and desk controllers, shared fetch helpers, responsive CSS and van illustration |
| tests | Unit and PostgreSQL integration tests, isolated adapter and optional Chrome, private replay and live suites |
| docs/phase-2, docs/phase-3 | Research history, proposals, decisions and recovery diagrams |
| pyproject.toml, uv.lock, .env.example, alembic.ini | Runtime, dependency resolution, configuration contract and migrations |
| docs/deployment.md | Single-service deployment, root Dockerfile, migration and rollback procedure. See the [Phase 7 release record](phase-7.md) |

Detailed commands and test isolation are in [CONTRIBUTING](../CONTRIBUTING.md). The [current interfaces](../ARCHITECTURE.md) supersede the original schema proposal.
