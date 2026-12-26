# PostgreSQL data model

**Original design proposal.** The [running schema](../../ARCHITECTURE.md) consolidates several entities below. PostgreSQL owns local decisions and evidence. The TMS owns shipment facts. The only workload needing an external write is a confirmed customer change or a consent withdrawal. A screen refresh never initiates one.

## Relationships

```mermaid
erDiagram
    TENANT ||--o{ CONTACT : isolates
    TENANT ||--o{ STAFF : authorizes
    TENANT ||--o{ QUOTA_USE : budgets
    CONTACT ||--o{ SHIPMENT : receives
    SHIPMENT ||--o{ NDR_CASE : experiences
    NDR_CASE ||--o| CONVERSATION : opens
    CONVERSATION ||--o{ ACCESS_GRANT : scopes
    STAFF ||--o{ ACCESS_GRANT : authenticates
    CONVERSATION ||--o{ MESSAGE : orders
    CONVERSATION ||--o{ PROPOSAL : revises
    PROPOSAL o|--o| OPERATION : authorizes
    NDR_CASE ||--o{ OPERATION : records
    OPERATION ||--o{ ATTEMPT : verifies
    NDR_CASE ||--o{ EVENT : explains
    NDR_CASE ||--o{ JOB : schedules
    TENANT ||--o{ JOB : owns
```

Access grants target **either** a staff user **or** a conversation. Jobs can be tenant-wide. The optional relationships in the diagram are refined by the constraints below. One operation may lack a proposal only for opt-out.

## Conventions and columns

Every table has a UUID primary key `id` and `created_at` timestamptz. Every child also has required `tenant_id` referencing tenant. Add unique (tenant_id, id) on referenced children. All references below are same-tenant composite foreign keys. All unique keys are tenant-scoped except explicitly global keys. Use RESTRICT on active parent deletion. No cascade may erase operation or consent evidence. Enforce locks, uniqueness and [foreign keys](https://www.postgresql.org/docs/current/ddl-constraints.html) in the database as well as application checks.

Types below use **time** for timestamptz, **ref** for UUID foreign key, **enum** for checked text, **sealed** for versioned authenticated ciphertext in bytea, **digest** for a server-keyed bytea lookup value and **?** for nullable. Use UTC instants, Asia/Kolkata business dates, integer paise and string PINs. Version and sequence fields are bigint. Closed enums reject unknown values on write. Unknown upstream values go to review.

| Relation | Columns beyond the conventions | Invariants and indexes |
|---|---|---|
| tenant | purpose enum demo/eval, credential_ref digest, credential sealed?, expires_at time?, paused bool, blocked_until time?, policy jsonb, policy_version int, last_sweep_at time? | Global unique credential_ref. No key shared between demo and evaluation. Block a conflicting purpose. Policy can narrow languages or actions, never weaken safety. |
| contact | phone_ref digest?, suppressed_at time?, hold_at time?, reason enum?, version | Unique non-null phone_ref within tenant. Lock the record before publication. If phone is absent create an isolated reference, never merge on name. |
| shipment | contact_id ref, awb_ref digest, awb sealed, display_suffix text, brand text, latest_status text, payment_mode text, cod_paise bigint?, current_fields sealed?, remote_opt_out bool, snapshot_at time?, version | Unique awb_ref. Nonnegative amounts. Lock for cross-case mutation checks. If contact binding changes, hold for review. |
| ndr_case | shipment_id ref, ndr_ref digest, ndr_external sealed, reason enum, remark_class enum?, attempt_no int, attempted_at time, ingested_at time, due_at time, language_hint enum?, eligible_at_intake bool, exclusion enum?, source_status text, intake_state enum, first_post_at time?, first_view_at time?, first_reply_at time?, resolved_at time?, outcome enum?, next_event_seq bigint, version | Unique ndr_ref. Unique (tenant_id,id,shipment_id) for child references. due_at = attempted_at + 30 min. Index tenant, intake_state, due_at, id for cases without a post. Index shipment_id and attempted_at. |
| staff | login text, password_hash text, role enum agent/supervisor/viewer, active bool | Unique normalized login. Store password hash only. Public demo accounts have no real tenant access. |
| conversation | case_id ref, state enum, locale enum, owner_mode enum, staff_id ref?, owner_epoch bigint, version, next_message_seq bigint, draft sealed?, clarify_count int, last_activity_at time, handed_off_at time?, close_reason enum? | Unique case_id. Only HUMAN may have staff_id and it must have one. Index tenant, owner_mode, last_activity_at. Locale en/hi/hinglish/ta/te or und before detection. |
| access_grant | kind enum invite/chat/ops/eval, token_ref digest, conversation_id ref?, staff_id ref?, expires_at time, consumed_at time?, revoked_at time? | Globally unique token_ref. Ops requires staff only, other kinds require conversation only. One-time invite consumption is atomic. No raw browser or grading capability stored. |
| message | conversation_id ref, seq bigint, role enum customer/bot/operator/system, kind enum, request_id uuid?, request_digest digest?, reply_to ref?, body sealed, masked_preview text, status enum, actor_id ref?, publication_ref text?, published_at time?, locale enum | Unique (conversation_id,seq), unique non-null (conversation_id,request_id) and (conversation_id,publication_ref). Bind reply_to to same conversation. Customer messages can have many ordered replies. No raw free text in preview. |
| proposal | conversation_id ref, revision bigint, action enum, target sealed, target_ref digest, policy_version int, state enum, presented_message_id ref, confirmed_message_id ref?, expires_at time, superseded_at time? | Unique (conversation_id,revision). One active presented proposal per conversation. Confirmation references a later customer turn in that conversation. One action per revision. Target never mutates. |
| operation | case_id ref, shipment_id ref, proposal_id ref?, trigger_message_id ref, kind enum, state enum, fingerprint digest, remote_key uuid, payload sealed, baseline sealed?, lease_until time?, generation bigint, last_error text?, first_dispatch_at time?, verified_at time?, review_reason text?, source enum web/eval | Composite case and shipment FK. Unique remote_key globally. Unique non-null proposal_id. Unique scoped shipment opt-out intent. See serialization below. |
| attempt | operation_id ref, ordinal int, phase enum preflight/write/verify/reconcile, started_at time, finished_at time?, http_status int?, error_class enum?, retry_after time?, evidence sealed?, observed_ref digest? | Unique (operation_id,ordinal). Record attempt before sending. Finalize once. No keys, payment links or raw upstream error dumps. |
| event | case_id ref, seq bigint, kind enum, actor_kind enum, actor_id ref?, message_id ref?, operation_id ref?, occurred_at time, source_ref digest?, facts jsonb | Append only, unique (case_id,seq) and unique non-null (case_id,source_ref). Index tenant, kind, occurred_at. Allowlisted masked facts, including cost units, provider version and retry class. |
| job | case_id ref?, operation_id ref?, kind enum scan/open/remind/handoff/reconcile, natural_key text, due_at time, state enum, lease_until time?, generation bigint, tries int, cursor jsonb? | Unique natural_key. Index due runnable work by state,due_at,id. One reusable scan row per demo tenant. One opener, reminder and silent handoff identity per case. No evaluation-wide scan. |
| quota_use | reserved_at time, purpose enum poll/interactive/urgent/recovery, request_ref uuid | Unique request_ref. Index tenant,reserved_at. Count reservations before outbound requests, including errors. Retain beyond the 60-second rolling window. |

### Constraints that protect effects

- Use [partial unique indexes](https://www.postgresql.org/docs/current/indexes-partial.html) on (tenant_id, shipment_id) for non-opt-out operations in PENDING, EXECUTING, UNKNOWN or RECONCILIATION_REQUIRED, and independently for kind OPT_OUT. Repeated STOP attaches to the same opt-out. A confirmed booking blocks a second booking via preflight even after the unique active-operation constraint releases.
- Verify that proposal, trigger, messages and operation refer to the same case and action, using composite parent keys or a transaction-level constraint trigger. Require confirmed proposal and current digest for every non-opt-out change. A raw operator message is never a confirmation. An opt-out uses its triggering turn directly.
- State domains are detailed in [dialogue](dialogue.md) and [recovery](recovery.md). Intake states are READY, HELD, POSTED, EXCLUDED and CLOSED. Owner modes are BOT, WAITING and HUMAN. Proposal states are PRESENTED, CONFIRMED, SUPERSEDED and EXPIRED. A correction creates a revision. Messages move from RECEIVED through PROCESSING to DONE or HELD for ingress, and from STAGED to PUBLISHED or SUPPRESSED for egress. Jobs use READY, CLAIMED, DONE, CANCELLED or REVIEW.
- Publication identities include opener, reminder, proposal revision, operator request ID or operation receipt. Only the first publication sets first_post_at. First post, view and customer reply have separate clocks. First contact is immutable even on replay. A view never starts a new conversation.
- Store a single timeline row per local event. TMS entries lack guaranteed unique IDs. Import a remote event using a keyed digest of shipment, normalized timestamp, type, protected detail and occurrence number among identical entries. Preserve equal-looking repeated bookings. Attach a new remote event to a case only when the attempt interval and operation match. Ambiguous history is shipment-level review evidence, never credited twice.

### Transactions, scans and retention

| Boundary | Locked or checked together | External work outside transaction |
|---|---|---|
| Intake page | Upsert contact, shipment, NDR, timeline and opener job if safe. Advance page cursor only after durable intake | Fetch next page only after commit |
| Accept turn | Lock contact → shipment → case → conversation → proposal → operation as applicable. Allocate sequence, bind request ID and persist STOP immediately | No model call on a blocked case |
| Interpret | Recheck version, inbound sequence, owner epoch, policy version, contact hold and prior target before updating draft | Masked extraction, PIN lookup and TMS reads |
| Dispatch | Verify authorization, persist operation and lease, reserve quota separately under tenant lock, check fences immediately before I/O | TMS POST and read-back with immutable key |
| Publish | Reacquire locks in consistent order, verify generation and consent, atomically record event, status and allowed reply | Browser reads committed messages only |
| Timer or poll | Claim due job in short transaction, release job lock before taking domain locks. Complete only under same generation | Worker delay or restart never creates a new business identity |

Use read committed transactions with explicit locks, version predicates and unique constraints. Queue claims can skip locked work. A stale lease holder may append diagnostic evidence but cannot publish or finalize. Avoid a tenant budget lock while holding case locks. Roll back and retry short local transactions on deadlock without wrapping external writes in the retry.

**Query cost.** Page by (due_at,id) for deadlines and (last_activity_at,id) for inboxes. Avoid joins that multiply attempts by messages. Aggregate first by operation, case and shipment before metric joins. Index case reason and attempted_at, shipment brand and conversation locale. Measure on 2,000 cases before adding more indexes. No warehouse or cache is needed for this pilot.

**Access and retention.** Select tenant from verified grant or credential on every request. Every repository method requires this scope, including jobs and exports. Keep encryption material separate from PostgreSQL. The proposed policy is to expire demo browser sessions after 8 hours, single-use invites after 15 minutes and evaluation capabilities after 24 hours of inactivity. Confirm grader timing before release. Expire credential material when no unresolved action needs it and its agreed review window ends. Keep only minimal protected consent references for the agreed suppression period. Retain redacted evidence through review. Never restore outbound activity from a backup without reconciling current consent and in-flight effects.

**Migration plan.** Create tenancy, contacts and shipment records first, then cases and access, then immutable operations and audit, then jobs and quota controls. Validate uniqueness and tenant restrictions on real PostgreSQL before enabling polling. Prefer additive migrations. Never roll back by dropping outstanding operations, consent or audit history.
