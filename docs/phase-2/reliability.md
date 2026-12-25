# 7 · Safe integration and recovery decisions

**Design proposal for review.** See [measured sandbox behavior](tms.md). The hard case is a remote change that succeeded when the caller saw no acknowledgement. The policy is to protect the customer before maximizing automated completions.

### What the guarantees mean

| Term | Meaning here | Limit |
|---|---|---|
| At-least-once delivery | A durable operation may be presented repeatedly until processed, assuming eventual recovery | More than one transport attempt is possible |
| At-most-once execution | Never repeat a dispatch whose outcome is uncertain | Protects against a replay but can lose an operation that never arrived |
| Idempotent operation | Replaying a logical operation has the same intended effect as applying it once | Does not prove it happened, guarantee identical HTTP bodies, or prevent a different key causing a second change |
| Exactly-once effect | One requested business effect despite retries | Requires both eventual success and durable deduplication across the entire uncertainty window. Neither is proven for this sandbox |

Target **one verified effect per confirmed intent, otherwise explicit review**. Local transactions cannot make TMS and PostgreSQL commit together. The TMS documents Idempotency-Key and the pilot tests support it. Retention and atomicity limits are unknown. Never promise unconditional exactly-once execution. [HTTP semantics §9.2.2](https://www.rfc-editor.org/rfc/rfc9110.html#section-9.2.2) and [AWS transactional outbox guidance](https://docs.aws.amazon.com/prescriptive-guidance/latest/cloud-design-patterns/transactional-outbox.html) explain why request replay and local durability are distinct concerns.

### Identity and invariants

1. Scope everything by an internal tenant reference derived from the credential using a server-secret keyed digest. Keep the actual bearer key encrypted and separately accessible only for outbound TMS requests. Never use tenant name, demo data or a user-provided URL to route a call.
2. A case is tenant + NDR ID. Attach its verified AWB. Serialize consequential decisions at tenant + AWB, including when two different NDRs concern one shipment. Suppress reminders across cases for an opted-out contact within the same tenant using a protected normalized contact reference. Do not link tenants.
3. A proposal has a server-issued identity, monotonically increasing revision and normalized target. Freeze the absolute IST date at proposal time. Show the customer the exact proposal. A correction invalidates previous consent. Treat repeated identical messages against a completed case as requests for status.
4. Canonical intent includes tenant, AWB, NDR, proposal revision, action kind and normalized required values. Normalize Unicode, harmless whitespace, field order, PIN as a string and slot vocabulary. Keep meaningful house-number punctuation. Exclude timestamps of receipt, generated prose and retry counts. Protect the fingerprint with a keyed digest. Persist the exact outbound body encrypted, including any note, separately from the fingerprint.
5. Enforce uniqueness on tenant + case + proposal revision + action. Compare payload fingerprint on conflict. Reuse only identical content. Add unique operation key per tenant and a database-enforced single unresolved shipment mutation per tenant/AWB. Maintain an independent urgent opt-out lane so a stuck booking cannot delay suppression. A new revision cannot bypass a pending, ambiguous or already booked state.
6. Persist one random opaque Idempotency-Key before the first POST. Send the same key and payload every time this operation is retried. No derived key from text alone. No changing payload under an existing key. One confirmed correction after dispatch needs reconciliation and operator authorization, never silently a second reattempt.
7. For web chat accept server-scoped message IDs with unique receipt constraints. The evaluator supplies text only. A repeated “yes” has no reliable independent transport ID. Bind it to the current unresolved proposal only, and return current status if already handled. Do not deduplicate arbitrary text forever. After conflicting changes require an explicit restatement or bound selection before a potentially stale generic confirmation can authorize a different action.

### Write-ahead and reconciliation

| Stage | Durable decision and transaction boundary | If interrupted |
|---|---|---|
| Receive | In a short transaction record receipt and sequence, consult consent and ownership, then release lock. STOP writes suppression immediately. Model interpretation occurs outside locks | On restart pick up unfinished receipt. Duplicate work must recheck sequence before publication |
| Propose | Recheck case version after inference, persist validated candidate and confirmation prompt atomically | Drop stale interpretation if another message, STOP or takeover won |
| Confirm | Lock shipment and case in fixed order, recheck latest proposal, ownership and suppression. Store customer consent, immutable PENDING operation, audit event and dispatch eligibility together | Existing operation wins duplicate inserts. Never create a second key |
| Execute | Claim with a short lease and generation number. Read current shipment outside the transaction. Verify pending state and guard conditions again immediately before POST. Record dispatch intent first | Expired EXECUTING becomes UNKNOWN, not an automatic new POST. A stale worker cannot finalize another generation |
| Verify | Read the same tenant's shipment and compare current fields and timeline with protected pre-write evidence | If reads fail or disagree, mark UNKNOWN. Do not trust cached POST acknowledgement |
| Commit | One short local transaction stores verified result, timeline and any authorized response. Unique publication per operation. Recheck sender and suppression | If commit was lost, reread remote state on recovery. Suppress bot publication after takeover or STOP |
| Deliver | Server exposes committed reply after final guard. Web and evaluation channels use identical decisions. Dashboard reads local history | A lost customer HTTP response does not require replaying an effect |

Use PostgreSQL row locks, uniqueness and conditional version updates. Take locks in a consistent order, never across model or TMS I/O. One application process can run request handlers and a periodic recovery loop. All timers, leases, intents and reply records survive restart. Guard the polling leader and claim due work durably during overlapping deployments. See [PostgreSQL locking](https://www.postgresql.org/docs/current/explicit-locking.html), [constraints](https://www.postgresql.org/docs/current/ddl-constraints.html) and [SQLAlchemy transactions](https://docs.sqlalchemy.org/en/20/orm/session_transaction.html).

| Operation state | Entry condition | Valid exit |
|---|---|---|
| PENDING | Confirmed and durably recorded, not yet dispatched | EXECUTING, or CANCELLED if superseded before send |
| EXECUTING | One active dispatch claim | SUCCEEDED on verified effect, FAILED on definitive rejection, UNKNOWN on ambiguity, CANCELLED only with evidence no send occurred |
| UNKNOWN | Timeout, lost acknowledgement, 5xx after possible dispatch, verification failure or abandoned lease | SUCCEEDED if proved, EXECUTING with same identity only when safe, otherwise RECONCILIATION_REQUIRED |
| RECONCILIATION_REQUIRED | Conflicting evidence, exhausted read budget, unknown key lifetime or possible external change | Operator validates remote evidence. Record decision, never a blind retry button |
| SUCCEEDED | Required remote postcondition verified | Terminal. Later drift is a separate incident |
| FAILED | Definitively rejected, no uncertain earlier effect | Terminal. Corrected proposal requires new consent |
| CANCELLED | Unsent and invalidated | Terminal. Never describe it as a rollback |

**Verification by mutation.** Compare a genuinely new timeline entry against the baseline as well as the latest fields. A pre-existing target is already satisfied, not a new rescue. If another actor might own the change, suppress repeat and mark attribution uncertain.

| Mutation | Positive evidence | Danger signal |
|---|---|---|
| Booking | REATTEMPT_SCHEDULED and next_attempt exact date and slot, new matching event | More than one new entry, another slot, old replay body |
| Address | Four normalized fields match and ADDRESS_UPDATED appears | NDR still open is expected. Never auto-schedule |
| Prepaid | PREPAID_PENDING and PAYMENT_LINK_SENT | Claiming payment receipt or sending a second link |
| Return | RTO_CONFIRMED and corresponding new timeline event | Older conflicting shipment state or mere customer abuse |
| Opt-out | Immediate local suppression plus opted_out true and CUSTOMER_OPTED_OUT when available | Retry failure must never undo suppression |

### Lost-response walkthrough

A customer confirms tomorrow morning. The service freezes the date, stores operation A, reads a still-eligible shipment, then submits key K. TMS commits and its reply disappears. The caller marks A unknown. A repeated confirmation attaches to A. A fresh shipment query showing that booking with one new matching timeline event permits success without a second POST. If the first read still shows the old state, wait briefly and read again. A single stale read is not proof of failure.

Allow at most one immediate same-key replay for an unchanged, eligible operation within the original request budget when the current evidence supports retry, no conflicting action is present and the original key is available. This relies on documented native deduplication. If key retention is uncertain after delay, the state conflicts or key support is unavailable, use read-only reconciliation and manual review. Never recreate the operation with a fresh key. For an API without idempotency support, an ambiguous write gets **no automatic second dispatch** without authoritative proof of non-execution.

### Quota, retries and timing

- Count reads, pagination, validation, writes, verification and retries in one per-credential rolling 60-second admission budget. Enforce at most 30 attempts. Reserve capacity for opt-outs and interactive verification. Avoid parallel SDK retry loops. Persist recently spent quota across restarts. Never switch tenant keys to evade limits.
- Proposed pilot budget for the demo tenant is 4 page reads/min at steady state, 22 interactive or reconciliation requests and 4 urgent slots, with urgent traffic also able to preempt unused work. At 50 records per page a stable 2,000-row scan takes 40 reads or about 10 minutes without failures. Do not fetch every shipment individually during discovery. At 30/min, 2,040 calls would require 68 minutes of average capacity. Evaluate only the requested AWB on grader keys, no tenant-wide auto-outreach there.
- Poll sequentially, follow next_page to null and periodically restart from page one with overlap and deduplication. Guard repeated pages. A closing case can shift subsequent pages. Persist sweep health and alert on missed first-contact deadlines. No second opener for an existing case, corrected address, prepaid pending or local suppression. On first contact in an unfamiliar tenant, check actual state first. For bulk onboarding use only an owned known-clean tenant with persisted suppression history. Pause outreach after lost history until safely recovered.
- Proposed initial limits for testing are a 2 s connect timeout and 5 s per read with an overall configurable interactive deadline, starting at 20 s. They are internal starting values. Evaluator timeout is unknown. Use up to three total transient read attempts with full jitter uniformly from zero to the smaller of 2 s and 250 ms doubled per retry. Respect the remaining budget. Avoid retrying at several layers.
- On 429 honor Retry-After in seconds or HTTP date, pause that credential, and include quota wait in the budget. On GET 5xx or network timeout retry with jitter. On POST ambiguity reconcile first. On 401/403 fix authentication, on 404 check tenant or missing resource, on 422 correct the field, on conflicts reload. Do not classify an earlier ambiguous outcome as failed just because a later request failed. [AWS retry guidance](https://aws.amazon.com/builders-library/timeouts-retries-and-backoff-with-jitter/) and [HTTP 429](https://www.rfc-editor.org/rfc/rfc6585.html#section-4).
- Evaluation turns wait for completion including required TMS writes. Do not return a queued-success response. If verification truly cannot complete, record an unresolved incident, stop automated execution and communicate an honest non-success. An error response or pending wording is not known to earn credit. No late autonomous mutation after returning an unresolved evaluation turn. Read-only recovery remains possible.
- A concurrent STOP fences future outbound activity immediately. A POST already in transit cannot be unsent. Reconcile it without further customer contact. Likewise takeover suppresses new bot activity and displays in-flight effects to the operator. This residual race is why a local lock alone cannot guarantee external cancellation.
