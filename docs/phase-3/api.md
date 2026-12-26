# API and screen contracts

For the implemented browser contract and differences from this design, see [running architecture](../../ARCHITECTURE.md).

Only the two evaluator POSTs are fixed by the [assignment](https://indiaaiopen.acciojob.com/aiopen/). Everything else in this document is proposed. UTF-8 JSON over HTTPS, same-origin browser sessions, ISO dates and offset-aware timestamps. The service generates all IDs. A customer never selects a tenant, mutation URL, external operation key or sender role. No secrets in examples.

## Evaluator boundary

Both hooks are enabled by EVAL_ENABLED on the deployed grading instance. With it off return 404. No additional header, browser login, invite, custom tool name, prior demo seed or hidden setup call. Never redirect to HTML. Never require a trailing slash.

| Method and path | Required input | Success · HTTP 200 |
|---|---|---|
| POST /api/eval/conversations | `{"awb":"EXAMPLE","tms_api_key":"<supplied-key>"}` | `{"conversation_id":"<opaque>","messages":[{"text":"Which day works for another attempt?"}]}` |
| POST /api/eval/conversations/{id}/messages | `{"text":"Tomorrow morning"}` | `{"messages":[{"text":"Should I request another attempt for 26 December in the morning?"}]}` assuming 25 Dec 2026 IST |

- Start validates the submitted credential only at the configured TMS, fetches NDR by AWB, checks exact identity and reads current shipment. Treat AWB as an opaque path segment. Confirm open status and consent. Missing, conflicting and mismatched records cannot fall through to a demo. Issue a random, unguessable, expiring capability. Only its digest is persisted. A repeated authorized start reattaches to the same case with a new capability and can return the stored opener without creating another post. If suppressed return no outreach. Closed business cases cannot acquire a new booking.
- Message delivery resolves that grant and serializes turns for its case. Only the current turn's authorized responses appear, in order. An empty messages array means silence, such as an already opted-out contact. A valid affirmative against a current proposal completes the mutation and required read-back before success. No queued 202 or interim fake success. A failed reconciliation returns an honest non-success and records an incident. Grader expectations for negative paths are unpublished.
- IDs are bearer capabilities. Never expose them in metrics, access logs, referrers, error bodies or demo lists. No raw payloads in validation responses. Do not extend the official body with an app session or client idempotency requirement. A text-only repeat cannot always be distinguished from a new user turn. Deduplicate business effects using proposal identity.

## Application contracts

All identifiers below are internal. A request ID is a fresh client UUID for one deliberate browser action. Same ID with different content gives 409. Retrying identical content returns the recorded disposition unless consent now prohibits publication. Browser mutations require secure session and CSRF token after session establishment. Verify Origin and use a pre-session CSRF nonce for login and invite exchange. version means the current server-issued case/conversation version, checked on mutation. Re-read on 409. STOP bypasses stale-version denial after valid authentication.

| Method and path | Input and caller | Result and constraint |
|---|---|---|
| POST /api/demo/session | Incognito reviewer chooses an allowed synthetic scenario, locale optional | Fresh demo-only link to an assigned case, limited TTL and issuance budget. No arbitrary shipment lookup or tenant key |
| POST /api/chat/session | Single-use invite from URL fragment submitted in body, remove fragment before navigation | Consume once, set scoped HttpOnly cookie, return case summary and locale |
| GET /api/chat | Chat cookie, optional after_seq | Masked brand and shipment suffix, case state, version, locale, owner mode, new published messages with sequence and current proposal, server_now. Record first view only for the bound case |
| POST /api/chat/language | locale en/hi/hinglish/ta/te or auto, request_id, version | Persist explicit selection or resume detection, preserve draft, return localized summary |
| GET /api/chat/slots | Chat cookie | server_now, today_ist, valid_until, policy_version and days with date, allowed slot codes and localized unavailable reason. No courier capacity claims |
| POST /api/chat/messages | text, request_id, version | Same decision service as grader. Return replies, new version, visible proposal and allowed actions. Empty turn rejected |
| POST /api/chat/selection | date, slot, policy_version, request_id, version | Recheck eligibility and propose a specific target only. No write |
| POST /api/chat/decision | proposal_id, revision, confirm or revise, request_id, version | Revalidate latest target. Return receipt after verification, corrected question or unresolved incident |
| POST /api/chat/help | request_id, version | Freeze bot, route to desk and record human request |
| POST /api/chat/stop | request_id | Persist immediate suppression, call TMS opt-out and report truthful status. Do not require another confirmation |
| POST /api/ops/session | Demo staff login and password | Rotate session ID, return authorized role and scope. Generic failure. Limit attempts |
| DELETE /api/ops/session | Staff cookie | Revoke grant. Never auto-release human ownership |
| GET /api/ops/cases | Staff, reason, brand, language, owner, state, consent, recovery, urgency, time range, cursor, limit | Masked page and totals, next_cursor, server_now and last_sweep_at. Default 25, max 100. Stable due_at and ID order for deadline view |
| POST /api/ops/search | Staff, exact AWB in protected body | Scoped exact-match masked case list. No sensitive search term in query logs |
| GET /api/ops/cases/{case} | Staff, optional after_seq | Transcript, owner and epoch, timeline, latest evidence, current intent, next due job, version and allowed actions |
| POST /api/ops/cases/{case}/claim | Agent or supervisor, version, request_id | One winner, increment owner epoch, freeze bot and reminders. Conflicts return 409 |
| POST /api/ops/cases/{case}/reply | Owner, text, owner_epoch, version, request_id | Policy-checked, customer-visible reply. Never authorizes shipment mutation |
| POST /api/ops/cases/{case}/release | Owner or supervisor, owner_epoch, reason, version, request_id | Return to waiting or explicit safe bot resumption. Invalidate stale drafts and confirmations. No automatic missed reminder |
| POST /api/ops/operations/{op}/verify | Supervisor, request_id, expected generation | Quota-limited read-only refresh of evidence. May record verified state. No new write or arbitrary retry |
| GET /api/ops/metrics | Staff, same cohort filters and as_of | Counts, numerators, denominators, median, unresolved age, cost basis, freshness and unavailable fields. No credential scope in response |
| GET /health/live and GET /health/ready | Platform | Process alive and database/schema readiness respectively. Minimal 200 or 503. No upstream call or secret disclosure |

Errors use `{"error":{"code":"STALE_PROPOSAL","message":"Review the current choice.","request_id":"<trace>"}}`. Use 400 malformed syntax, 401 failed authentication, 403 unauthorized role, 404 scoped absence or invalid capability, 409 stale or conflicting state, 422 invalid shape, 429 with Retry-After for admission exhaustion, 503 unavailable or unverified operation. Invalid delivery preferences inside a valid chat message get a localized correction, not a transport failure. Never retry an ambiguous business write from the browser. No upstream stack or raw error is exposed.

## Interfaces on screen

| Surface | Components and interactions | States and recovery |
|---|---|---|
| / | Simulation disclosure, synthetic scenario launcher and separate staff login | Ready, rate limited, provider degraded or demo exhausted. No access to evaluator tenants |
| /chat | Phone-width transcript, masked shipment banner, auto/manual language, composer, slot choices, inline protected address summary, confirm/revise, request person, STOP | Loading, collecting, awaiting confirmation, verifying, waiting for human, owned, no service, closed and suppressed. Preserve unsent draft on transient errors. Disable stale confirmation, make STOP immediately available |
| /ops | Time range and filter bar, first-contact queue, count cards, owner and TMS status, searchable list and split detail pane | Loading, empty with filter reset, fresh, stale, overdue, read-only, claim conflict. Preserve focus and selected row on refresh |
| /ops/cases/{case} | Masked conversation, ownership control, timeline of proposal, decision and remote evidence, scoped operation attempts, guarded reply | Waiting, claimed here, claimed elsewhere, opt-out, unresolved, verified and closed. Hide unauthorized controls. Explain why a blocked action is unavailable |
| /ops/metrics | Posted, viewed, replied, provisional recovery, RTO, median, handoff, safety and failures linked to constituent cases | Display cohort and denominators. No-data is distinct from zero. Never call a booking a delivered rescue |

Use short foreground polling against local state, starting at three seconds. On resume refetch a complete snapshot. After two missed refreshes show stale age, disable consequential stale actions and allow STOP to retry safely. Use actual server times, keyboard-accessible controls, visible focus, text urgency labels, native-script fonts and a polite live region for new messages. Countdown ticks must not be read aloud every second.
