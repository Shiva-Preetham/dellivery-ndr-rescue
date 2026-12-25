# 9, 12–17 · Technology choices and feasibility

## 9. Comparison

Estimates are rough focused hours for an experienced solo builder to establish each piece in this project, not benchmarks or commitments. Rows overlap, especially libraries and framework setup. The delivery plan below uses separate work packages.

| Technology | Advantages | Disadvantages | Implementation time | Recommendation |
|---|---|---|---|---|
| Python 3.12 and [FastAPI](https://fastapi.tiangolo.com/advanced/templates/) | Installed locally, typed JSON endpoints and same-service HTML, simple Python evaluation tooling | Need explicit session controls and durable task handling | 1–2 h base | Use one application for both interfaces |
| [Pydantic strict validation](https://docs.pydantic.dev/latest/concepts/strict_mode/) | Rejects many accidental type conversions, clear contract tests | Valid shape does not imply consent or semantic correctness, raw validation errors can contain sensitive values | 0.5–1 h | Use for hooks, upstream results and model candidates, with explicit semantic checks |
| [SQLAlchemy 2](https://docs.sqlalchemy.org/en/20/orm/session_transaction.html) with PostgreSQL driver | Visible transaction boundaries, database constraints and repeatable migrations | Easy to hold sessions across external I/O if careless | 1–2 h foundation | Use short units of work and reviewed schema changes |
| [Django](https://docs.djangoproject.com/en/5.2/intro/overview/) | Integrated sessions, administration and ORM | Custom APIs and live inbox still required. Switching a familiar stack may cost time | 2–4 h base | Strong alternative if already faster with Django |
| TypeScript server with React | Shared browser and service types | Additional client build and different evaluation tooling for this proposal | 3–5 h foundation | Consider only with existing proficiency |
| [PostgreSQL](https://www.postgresql.org/docs/current/explicit-locking.html) | Durable shared state, row locks, unique constraints, concurrent operations and timers | Network dependency, pool limits, cost | 1–2 h provisioning and migration smoke checks | Use in deployment and integration tests |
| [SQLite](https://www.sqlite.org/whentouse.html) | Simple local file, easy disposable fixtures | Serialized writes, host filesystem risk and different locking behavior | Under 1 h | Fine for disposable analysis. Do not use it to claim PostgreSQL race tests passed |
| Server-rendered HTML, CSS and small browser scripts | Two views, one origin, no separate UI build, easier incognito handoff | Must explicitly handle stale views and focus while refreshing | 4–6 h lean chat and queue | Use Jinja templates with small incremental fetches |
| [React and TypeScript](https://react.dev/learn/typescript) | Strong component model and state typing for complex inbox | More tooling and client state to reconcile with server | 6–10 h comparable UI | Defer unless demonstrably quicker for the builder |
| [Tailwind CSS](https://tailwindcss.com/docs/installation/using-vite) | Fast consistent styling with familiarity | Adds a build step if not already present | 0.5–1.5 h setup | Optional, plain responsive CSS sufficient |
| Direct API plus explicit conversation state | Small inspectable contract, easy fake responses, one provider active | Must handle ambiguity, retries and prompt hygiene | 2–4 h model boundary | Select with reviewed deterministic policies |
| [LangGraph](https://docs.langchain.com/oss/python/langgraph/overview) | Durable graph workflows and human interruption | Extra persistence and state coordination. Does not solve external write atomicity | 3–6 h integration | Defer unless workflow complexity expands |
| [pytest](https://docs.pytest.org/en/stable/how-to/parametrize.html) plus [HTTPX transports](https://www.python-httpx.org/advanced/transports/) | Parameterized gold cases, HTTP contract checks, controlled lost replies and failures | Stubs can drift from actual sandbox | 2–4 h initial coverage | Use mocks plus real PostgreSQL and a few synthetic sandbox checks |
| Real integration and browser checks | Detect tenant, timing, authorization, deployment and UI faults missed locally | External limits and intermittent failures | 2–3 h focused pass | Required release evidence. Avoid live mass replay |

### Deployment comparison

| Technology | Advantages | Disadvantages | Implementation time | Recommendation |
|---|---|---|---|---|
| [Railway Hobby](https://docs.railway.com/reference/pricing/plans) plus [PostgreSQL](https://docs.railway.com/databases/postgresql) | App and persistent database in one project. $5 monthly subscription goes toward usage | Metered usage may exceed $5, requires account eligibility, budget and backup checks | 1–2 h | First choice if authorized. Keep [serverless sleeping](https://docs.railway.com/reference/app-sleeping) off, same region, verify data after redeploy |
| [Render paid web and PostgreSQL](https://render.com/hosting/postgresql) | Predictable example size and managed database | Example of $7 web, $6 database compute and $1.50 for 5 GB storage totals $14.50/month before extras | 1–2 h | Good fallback if predictable billing or account readiness wins |
| [Render free](https://render.com/docs/free) | Low setup expense | After 15 minutes of inactivity web service can sleep, local disk is ephemeral, free PostgreSQL expires after 30 days | 1–2 h | Unsafe unattended default for Dec 25–Jan 31. Cannot count on initial deployment surviving |
| Always-on existing host plus [Neon](https://neon.com/pricing) | Reuse infrastructure and independent managed PostgreSQL | Verify cold wakes, storage, backups and plan limits. Constant timer polling can keep compute active | 2–4 h if existing host is ready | Lower incremental cost only when a suitable host is already available |

**Example cost calculation.** At Railway's listed rates, a hypothetical combined 0.75 GB average memory, 0.05 average vCPU, 1 GB persistent volume and 1 GB outbound traffic for a month would consume about $7.50 + $1 + $0.15 + $0.05 = $8.70 before extras. These resource levels have not been measured. Subscription credit applies as specified by the plan. Budget across both calendar months, monitor actual use and account expiry. A hard cutoff before Jan 31 could disable evaluation. No spending, subscription or deployment is authorized by this document.

## 12. Differentiators

| Choice | Business value | Engineering evidence | Complexity | Evaluation area and feasibility |
|---|---|---|---|---|
| Lost-response investigation view | Avoid courier double booking | One dispatch identity, attempt count, fresh state, discrepancy marker | Medium | Integration and write-back. Core, do first |
| No re-contact of open-but-handled cases | Protect privacy and brand trust | Re-poll after opt-out, address and prepaid. No duplicate opener | Low–medium | Safety and write-back. Core |
| Native Hindi and Tamil replies with Hinglish correction | Reduce avoidable clarification | Side-by-side four-language replay and corrected PIN | Medium | Agent and possible bonus. Include early |
| Live serviceability decision | Fewer bad routing changes | Malformed, unsupported and supported PIN paths, no invalid write | Low | Agent and potential bonus. Core for client |
| Takeover with pending-write evidence | Desk can intervene safely | Two-session handoff with stale reply suppression | Medium | Operations and safety. Core |
| Gold replay plus cost per verified correction | Client sees quality and budget trade-offs | Per-action results, held-out errors, no false claims of delivery | Medium | G1 and engineering. Include after core passes |
| Small per-brand policy table | Demonstrates reuse across clients | Different tones, allowed languages/actions, protected global safety | Low–medium | G2. Conditional on time |

Defer voice outreach. Consent, phone onboarding, cost and demonstration complexity compete with core correctness. The bonus has a shared ceiling and no published individual allocations.

## 13. Recommended stack

Python 3.12, FastAPI, Pydantic, SQLAlchemy 2, PostgreSQL, HTTPX, Jinja2, small browser scripts and responsive CSS, a Sarvam-first structured model adapter after acceptance checks, pytest and one continuously running application on Railway with PostgreSQL. No new Kubernetes, Kafka, Redis, separate worker service or second frontend deployment for this pilot.

## 14. Decision rationale

- There are two externally fixed evaluation routes, one customer experience and one desk. One service prevents behavior drift and simplifies authentication and deployment.
- Recovery and ownership must survive restarts. Persist pending work and time-based actions in the same authoritative database as case decisions. An in-memory timer or process-only queue is insufficient.
- Customer turns must wait for required changes. Use inline operation execution with a durable record and a recovery mechanism. Scheduled work and reconciliation can be claimed in-process without treating that process as the source of truth.
- A natural-language model serves one limited interpretation role. All side effects have independently testable prerequisites. A new model must pass the same behavioral contract before substitution.
- Use polling against the TMS and incremental reads from the app for the UI. No additional webhook or socket infrastructure is necessary to demonstrate a live, takeover-capable desk.

## 15. Unverified decisions

1. Actual provider account, region, JSON schema support for the selected model, January costs, latency, retention and accuracy in each language.
2. Hosting eligibility, real spend, idle behavior, backups, secret rotation and stable availability through Jan 31.
3. TMS idempotency retention, read visibility and concurrent unrelated writers, grader timeout and behavior on unresolved errors. A documented key is not a universal guarantee.
4. Approved reminder interval, handoff interval, inline opt-out receipt, suppression scope and safe treatment of already elapsed same-day slots.
5. Definition of rescue and downstream delivered/returned cohort. No known method to calculate true RTO reduction from the pack.
6. Organizer treatment of late-start commit distribution. The portal asks for commits across five days and its stated date range spans seven calendar dates. Preserve real history and clarify eligibility. No backdating.
7. Whether any extra documentation or deployment constraints are added after this review. Check the signed-in form again before sending.

## 16. Five highest engineering risks

| Rank | Failure | Impact | Mitigation and stop condition |
|---|---|---|---|
| 1 | Duplicate or stale mutation after lost acknowledgement | Wrong courier run | Verify one effect after replay and restart. Stop automated retries on conflicting evidence |
| 2 | Re-contact after STOP or PII disclosed to model, logs or another tenant | Consent and privacy failure | Immediate suppression, protected identity and synthetic leak tests. Block release on failure |
| 3 | Incorrect multilingual intent or false confirmation | Wrong address, return or financial promise | Strict candidate validation, explicit current proposal, controlled copy and handoff |
| 4 | Grader contract, quota or uptime failure | Live mandatory items cannot be assessed | External fresh-key test, rate-budget instrumentation and unattended deployment check |
| 5 | Bot, timers and operators race | Conflicting replies, duplicate reminders or misleading metrics | Durable version checks, one owner, unique timer, pending-write visibility and two-session tests |

## 17. Deadline and feasibility

At 11:30 IST on 25 Dec 2026 the remaining calendar windows would be **36 h 29 min** to 26 Dec 23:59 and **60 h 29 min** to 27 Dec 23:59. The first date is an internal readiness target consistent with the earlier [public rules](https://acciojob.com/aiopen/rules). The second is the [participant portal](https://indiaaiopen.acciojob.com/aiopen/) cutoff confirmed in Phase 1. These windows include sleep, review and provider delays. Only the participant can confirm actual hours available.

| Proposed order after review | Focused effort estimate | Evidence to move on |
|---|---:|---|
| 1. Discovery, access and thin deployed contract | 2–3 h | Scope note outline, real sandbox, private secrets, fresh-key lookup through deployed hook |
| 2. One verified booking including replay | 4–6 h | Both hooks, consent, ledger, recovery and TMS timeline after dropped acknowledgement |
| 3. Other actions, multilingual controls and safety | 4–6 h | PIN, RTO, payment, STOP, abuse, no promises, four modes and corrected fields |
| 4. Polling, reminders, web chat and desk | 5–7 h | Full workflow, one handoff, filters and reconciled metrics |
| 5. Failure tests, live regression, docs, walkthrough rehearsal | 4–6 h | Clean browser and checkout, complete records, required files, incident explanation |
| **Estimated core** | **19–28 h** | **Planning range, no guarantee. Optional extensions require additional time.** |

**Feasibility judgment.** A focused vertical slice and core completion are plausible by the portal cutoff if access is available promptly. The internal target is aggressive, especially with solo work, review time and no existing application. Keep an overnight recovery margin. If behind, remove optional G2, voice, framework changes and UI polish before compromising consent, write safety or evaluator compatibility. Preserve all mandatory paths and report gaps honestly. Never trade private data or a fake success response for apparent completeness.
