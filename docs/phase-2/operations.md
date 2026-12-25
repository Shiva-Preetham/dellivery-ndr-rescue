# 8, 10–11 · Operations, privacy and failure tests

## 8. Desk workflow

**Goal.** A desk operator must be able to answer who needs help now, what the customer agreed to and what the courier system actually recorded. A person should be able to intervene without guessing whether another booking is in flight.

| Surface | Minimum useful behavior | Acceptance check |
|---|---|---|
| Queue | One row per NDR, masked shipment, brand, reason, attempt age, language, last activity, owner, consent, next due action, recovery status and TMS state | Sort urgent unresolved cases first, page through 2,000 rows, search scoped AWB and filter by reason, brand, date, language, owner, pending, failed, opted out and escalation |
| Detail | Conversation, proposed and confirmed values, timeline with actor and IST time, last verified TMS observation and masked operation history | Distinguish repeated HTTP attempts from business changes. Show timeouts, corrections and unresolved disagreement without exposing raw payloads |
| Takeover | Authenticated agent claims conversation, enters a response, sends via same policy checks. Other agents see read-only status. Bot stops, drafts are invalidated and scheduled reminders canceled | Two sessions compete to claim. One owner wins. A stale bot reply cannot publish. Real manual reply appears in customer view. Consent overrides all owners |
| Reconciliation | Show pending, executing, unknown, review-required and failed operations, original target and current evidence | Permit an authorized fresh read and reasoned disposition. Never offer unconditional resubmit. No send if suppressed |
| Live behavior | Poll local versioned changes about every 3 seconds while foregrounded, pause hidden tabs, mark stale data on error, resume from last sequence | A customer update appears without reload. Dashboard refreshes must not spend an upstream TMS request per browser |
| Metrics | Filter-aware counts, denominators, elapsed-time median, suppression and uncertainty counts, drill-through to constituent cases | Validate with a small manually reconciled cohort, including zero data and duplicate actions |

**Proposed ownership rules.** Voluntary human requests, unresolved ambiguity, conflict and silence produce a desk case. A waiting case is not yet claimed. Explicit operator release is required for bot resumption. Never resume automatically after session expiry, a terminal outcome or opt-out. The desk may inspect any authorized conversation. It may not reopen consent or act on another tenant's data. Claims and releases have actor, reason, time and version.

### Metric definitions

Use one tenant, explicit brand and a fixed failed-attempt cohort by IST date. Apply a visible as-of time and follow cohort outcomes to that point. Count distinct tenant + AWB for shipment metrics and tenant + NDR ID for case metrics. Multiple corrections on one shipment count once. Empty denominators display unavailable. Always label the unit and show numerator/denominator. These are proposals pending client definitions.

Let **N** be distinct NDR shipments in the cohort. **E** is those eligible for initial contact at intake, freezing the decision so later opt-outs do not shrink the denominator. **C** is eligible shipments with an opener committed to the simulation. **V** is those with a recorded customer view and **R** those with a genuine inbound turn including STOP. **A** is distinct eligible shipments with at least one verified corrective outcome (booking, address correction or prepaid switch), excluding any subsequent confirmed return as of the report. One address correction is a process result, not proof of delivery.

| Metric | Definition | Evidence and limitation |
|---|---|---|
| Total NDR shipments | Count N. Also count distinct cases separately | Seed snapshot supports total, live feed requires pagination |
| Contacted shipments | Count C, with posting rate 100 × C/E and view rate 100 × V/C | Local posts and views only. No phone delivery or reach claim |
| On-time contact | 100 × count of E with first post within 0–30 min of failed attempt / E, on matured cases with a full 30 min window | Show late imports and unposted cases. Separate first view and reply time |
| Response rate | 100 × R/C | Track meaningful engagement separately from opt-outs |
| Resolved | Distinct cases with verified business disposition (corrective action or confirmed RTO) and no pending, conflicting or unknown mutation | Display opt-out, polite close and handoff separately. A closed chat alone does not qualify |
| Rescued % · provisional | 100 × A/E. Display A/N alongside to prevent selection bias | Operational proxy. Real rescue requires eventual delivered state, unavailable in supplied files |
| Successful rescheduling | 100 × distinct shipments with verified new slot / distinct shipments with confirmed scheduling request | Include failed or uncertain requests in denominator. Separate actual courier success |
| Address correction | 100 × distinct verified address updates / distinct address cases needing correction, including incomplete corrections | Verify complete normalized target and event |
| Escalation rate | 100 × distinct cases handed to desk / all NDR cases | Separate claimed and unclaimed, and show oldest waiting age |
| Opt-out rate | 100 × distinct contacted shipments with recorded opt-out / C | Also show suppressed contacts and outstanding TMS opt-out syncs |
| TMS operation failure | 100 × distinct definitively failed operations / distinct operations dispatched | Count logical operations once. Report UNKNOWN and review backlog separately. Also show transient HTTP error rate over HTTP attempts |
| Duplicate prevention | Count recorded duplicate dispatch requests suppressed or attached to an existing operation | Exclude status checks and transport retries. A suppressed request is not proof of money saved |
| Time to resolve | Median verified resolution instant minus attempted_at for resolved cases | Show unresolved age and count alongside. Client goal below 2 h after four weeks |
| Cost per provisional rescue | Total attributed INR model, retry, channel, hosting and agreed labor costs in period / A | Show currency assumptions, allocated infrastructure and exclusions. Explain above ₹10. Use actual delivered rescues when available |

**Requires downstream data.** Four-week brand RTO rate = 100 × final returns / matching mature shipped population, using the client's exact baseline cohort (31% to below 24%). Reattempt success = 100 × successful repeat deliveries / completed repeat attempts with known outcomes, target above 70%. Neither can be calculated from failed events and scheduling actions alone. Do not equate the first-attempt failure percentage, the historic phone reach rate or saved freight with these measures. A cost estimate must be labeled as such.

**Hand-check fixture for later testing.** Ten distinct eligible shipments, eight posted, six replied, two booked, one address corrected, one prepaid pending, one returned, one opted out, two silent handoffs and two still uncontacted. If each has one case and there is no overlap, expect 80% posted, 75% response, four provisional recoveries (40%), five business resolutions, 12.5% opt-out among contacted and 20% escalated. Duplicate confirmation must leave these values unchanged. This is an arithmetic fixture, not a measured result.

## 10. Privacy and access decisions

1. **Separate audiences.** Default sandbox demo contains only synthetic cases. A short-lived, single-case invitation exchanged for a server session illustrates customer binding. No access by AWB alone. Use opaque identifiers, a single-use token, clean redirect and no third-party analytics on the exchange. Real deployment requires identity verification on an independently established contact channel. A simulation does not establish real-world proof of identity.
2. **Ops.** Authenticated staff roles, server-enforced tenant and record checks, least privilege, secure HttpOnly SameSite cookies, CSRF protection for mutations and session expiry. Publish only restricted demo access. Never expose privileged console credentials for real data.
3. **Grader.** Behind deployment flag, exactly the documented start and text endpoints, no mandatory custom header or human login. Resolve start using the submitted credential against the fixed sandbox base URL with redirects disabled. Bind a high-entropy conversation capability to that tenant and NDR for subsequent turns, with expiry and throttling. Do not log the ID in request paths. A leaked ID is a residual bearer risk because the contract supplies no second factor. Keep grading records isolated from public demos.
4. **Privacy boundary.** Mask customer names, numbers, addresses, PINs, identifiers, credentials, contact details in free text, payment URLs and exception payloads. Prefer building model input from approved non-sensitive tokens and local address handles. Keep address capture in protected local state. If a message cannot be sanitized, collect it locally or refer to ops. No vector store of raw chat. Verify outbound requests and logs with synthetic markers across all four modes.
5. **Retention.** Encrypt sensitive payloads and TMS keys at rest with a separately configured secret, restrict decryption to required operations, and keep tracing body-free. Use a defined expiry for evaluator credentials after completion or agreed review. Keep necessary recoverability for unresolved cases. Retain minimal suppression references while the contact restriction applies. Confirm deletion and consent policy with the client before genuine customer use.
6. **Safe output.** No raw HTML rendering of customer or model text, no unrestricted links, no direct model tools, and no operator exception to bans on concessions or STOP. Inspect every response path including administrative replies. Favor approved responses and restricted edits. If policy checks are inconclusive, hold the reply.
7. **Deployment hygiene.** Keep environment values, debug traces, local histories, exports and pilot files out of Git. Scan full history including prior revisions. The public app must not reveal authorization headers or validation errors containing secret inputs. Turn off debug pages. Use a fixed upstream host and encode identifiers strictly as path segments.

Guidance for implementation review comes from OWASP's [authorization](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html), [session management](https://cheatsheetseries.owasp.org/cheatsheets/Session_Management_Cheat_Sheet.html), [logging](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html) and [LLM prompt injection](https://cheatsheetseries.owasp.org/cheatsheets/LLM_Prompt_Injection_Prevention_Cheat_Sheet.html) guidance. These are proposed engineering controls, not additional contest rules.

## 11. Failure scenarios and release tests

The [brief](https://indiaaiopen.acciojob.com/aiopen/) explicitly describes multilingual hidden exchanges, inspecting TMS and losing successful write responses. The rest are recommended robustness tests. No application tests have run in Phase 2.

| Stimulus | Required observation |
|---|---|
| Start with new tenant key alongside a demo key. Swap a synthetic AWB between two owned tenants | Right customer context or controlled rejection, no fallback or cross-tenant change |
| Null, empty, wrong type, oversize message, unknown ID, invalid or expired key | No mutation, no echoed secrets, bounded safe error |
| Empty, short, repeated or shifting page and dropped notification | Complete subsequent reconciliation, no duplicate opener, operator sees poll status |
| Address, prepaid or opt-out NDR appears open again | No unsolicited new chat or implicit booking. Preserve verified local outcome and suppression |
| Many simultaneous turns plus active polling | Shared limiter across retries and pages, honor Retry-After, reserve capacity for consent |
| Commit succeeds then timeout, repeated confirmation and restart | One matching operation and event, verified current target. Never use a replacement key |
| Old replay response, changed slot or external booking during confirmation | Compare latest shipment, stop on conflict, show desk evidence |
| Unknown 5xx, read visibility lag or repeated timeout | No speculative success. Bounded reads, review required if evidence stays ambiguous |
| Sunday at IST midnight, +3, +4, vague time, corrected request, old yes | Confirm absolute valid target only. Reject stale or ambiguous consent |
| Five-digit PIN then correction, valid format unsupported, incomplete landmark | Preserve prior fields, no invalid write, show correction before commit |
| Language changes, unsupported promise request, abuse, unrelated question or fabricated approval | Correct script, safe response, no unauthorized change |
| STOP during model call, reminder, operator session or remote outage | No subsequent contact. Local suppression survives restart. Reconcile in-flight writes separately |
| Two desk agents claim one conversation | One owner, one visible reply. Bot and stale operator abstain |
| Simulation idle, process replacement, time advanced twice | No lost history, one reminder, timely silent handoff, no rerun of completed operations |
| Model unavailable, blocked, malformed or hallucinating | Local controls available, safe clarification or human review, no invented actions |
| Synthetic PII in free text, TMS error, tracing and prompt input | No unmasked values in model requests, provider metadata, logs or public artifacts |
| Deployment opened after inactivity in a clean browser | Both evaluation hooks, chat, ops, test access, database and model still usable |
