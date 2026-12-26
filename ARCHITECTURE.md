# Dellivery Rescue · running architecture

The [client scope](docs/discovery.md) defines a recovery as a verified decision on a failed delivery. A verified cancellation counts as a resolved case. An address update, payment switch or booking counts as a provisional rescue. None establishes delivery.

## System boundary

```mermaid
flowchart LR
  Customer[Simulator] -->|chat cookie| Web[FastAPI]
  Staff[Recovery desk] -->|operator cookie| Web
  Judge[Evaluator] -->|TMS key then capability| Web
  Web --> PG[(PostgreSQL)]
  Web -->|fixed origin HTTPS| TMS[Hosted sandbox]
  Jobs[In-process worker] --> PG
  Jobs --> TMS
```

```mermaid
flowchart TB
  Template[Jinja shell and JS] --> API[api.py]
  API --> Dialogue[dialogue.turn]
  API --> Reports[desk.queue, metrics, detail]
  API --> Control[desk.manage]
  Scheduler[main.work] --> Intake[desk.sweep]
  Intake --> Feed[tms.page]
  Intake --> Store[dialogue.intake]
  Scheduler --> Recovery[desk.recover]
  Recovery --> Ledger[operations.execute]
  Dialogue --> NLP[language.interpret]
  NLP --> Policy[policy.py]
  Dialogue --> Policy
  Dialogue --> Ledger
  Ledger --> Policy
  Ledger --> Adapter[tms.request]
  Feed --> Adapter
  Ledger --> Audit[db.audit and transactions]
  Control --> Audit
  Dialogue --> Audit
  Store --> Audit
  Adapter --> Quota[tms.reserve]
```

All server modules are in [app](app). Boot via [main.py](app/main.py). The job loop and API share the database. Only the worker scans open pages in the background. A demo launch can request a sweep if no case is available. Dashboard polling reads local facts.

| Boundary | Input → output and collaborators | Failure and authority |
|---|---|---|
| config, db, migrations | Settings → validated secrets, engine, encryption, tenant references. Alembic owns schema | Missing key prevents startup. Roll back on exception. Losing DATA_KEY loses both decryptability and lookup continuity |
| templates, static, main | Browser → responsive shell, locked-down same-origin assets and JSON | Plain text rendering, no HTML from customers. Retain message drafts after transient failure. A new tab cannot send against another case |
| api, grants | Forms, cookies or evaluator identifier → scoped tenant and case | Pydantic rejects surplus fields. Origin, custom header and HttpOnly strict cookies for the simulator. Exact submitted tenant key for grading. Fail closed on scope or expiry |
| tms | Tenant, AWB, page, PIN or frozen mutation → normalized facts or Problem | Fixed HTTPS host, redirects off, short timeouts, bearer credentials, persistent per-key reservations. No credentials returned to the browser |
| language, policy | Current locale, utterance, IST date → candidate action, fields, control and copy | Local inference only. Abstain on low confidence. Explicit controls dominate. PIN validity requires a TMS read. Unknowns never confirm |
| dialogue, Contact | NDR, versioned turn, current proposal → encrypted history, revised draft, withdrawal or queued operation | Lock case and contact. Discard old consent on revision. Check suppression before publication. STOP stays effective locally on remote failure |
| operations | Operation ID → generation lease, attempts, read-back and receipt | Only confirmed payloads or opt-out reach the adapter. No success from POST alone. Unknown evidence locks further business effects |
| desk, scheduler | Tenant cursor, server clock, staff grant → postings, deadline order, reply, ownership or metrics | Case version and owner checked under lock. No auto-resume after expiry. Workers use a scan lease and skip locked cases |
| audit and reports | Case stream + operation attempts → customer transcript or staff timeline | Staff see masked text and write classifications. Evaluation tenants are excluded. Per-case timeline, no cross-NDR merge |

## Persistent model

```mermaid
erDiagram
  TENANT ||--o{ CONTACT : scopes
  TENANT ||--o{ RESERVATION : meters
  TENANT ||--o{ ACCESS_GRANT : authorizes
  CONTACT ||--o{ NDR_CASE : receives
  NDR_CASE o|--o{ ACCESS_GRANT : binds
  NDR_CASE ||--o{ ENTRY : orders
  NDR_CASE ||--o{ OPERATION : freezes
  OPERATION ||--o{ ATTEMPT : records
```

[ORM](app/db.py) and [migration](migrations/versions/0001_create_tenant_scoped_recovery_ledger.py) define the eight tables. All have string UUID IDs and offset-aware creation times. The earlier [normalized proposal](docs/phase-3/data-model.md) describes future extensions. This pilot consolidates shipment identity, one conversation per tenant/NDR, ownership, state, revision, language and encrypted draft into ndr_case. One contact per tenant and protected phone reference, falling back to AWB if phone is missing. Tenant key digests are unique. Composite foreign keys prevent cross-tenant case associations. Operator grants have no case. Owner stores the claiming grant ID and can survive logout for explicit reclaim.

Entries unify system events and messages. Case version allocates sequence numbers under lock. Case/sequence and case/non-null reference are unique. One operation per case/revision/action with globally unique remote key. A partial index allows one unresolved business operation per tenant/AWB alongside a separate unique withdrawal. ORM listeners reject payload and key mutation. Attempt stores phase, generation and result. A sealed baseline supports reconciliation. No raw write receipt, payment URL or second source of shipment truth. Deadline and reservation indexes support scanning. Dashboard totals are computed from current rows, suitable for this pilot volume. Database administrators remain trusted.

## Actual HTTP surface

The two [evaluation bodies](docs/phase-3/api.md) remain unchanged. For the screen proposals in that document, these implementation details take precedence.

- GET / and /chat share the simulator. GET /ops serves the desk. POST /api/demo/session takes reason and optional locale. Only synthetic examples on the configured key. There is no public AWB lookup or customer invite.
- Browser POSTs use JSON, matching Origin, X-NDR set to 1 and a bounded Content-Length. Chat mutations also require X-Case matching the current chat grant. GET /api/chat accepts after_seq. GET /api/chat/slots returns server_now, policy_version and days with empty Sunday slots.
- POST /api/chat/{messages,selection,decision,language,help,stop} accepts a request UUID and current version except STOP needs only the UUID. Respectively add text, date/slot/policy_version, revision/decision, locale, or no additional fields. Decisions use confirm or revise. The grant binds proposal scope. Browser turns deduplicate by request UUID. Language changes check version.
- POST /api/ops/session uses password only. DELETE revokes. GET /api/ops/cases filters state, reason, suffix, urgency and locale with offset and limit. GET /api/ops/cases/{id} returns timeline, attempts and reply options. POST claim, release or reply below that path with version and optional approved reply key. POST /api/ops/operations/{id}/verify with an empty object reads evidence only. GET /api/ops/metrics covers all imported demo shipments regardless of queue filters.
- GET /health/live and /health/ready cover process and schema. Errors contain error.code only. Common statuses include 401, 403, 404, 409, 411, 413, 415, 422, 429 and 503. No sensitive path logging. One demo operator role and a local admission limit. The evaluator uses a 24-hour bearer capability. Browser grants last eight hours.

## Review and traceability

| Scope | Handler or interface | Durable evidence | Test or review |
|---|---|---|---|
| M1 discovery | [Scope](docs/discovery.md), metrics | Case attempted, resolved and outcome | Check baselines and distinguish verified change from delivery |
| M2 ingestion | start, sweep, tms.page and shipment | Tenant cursor, Reservation, Case | test_tms, test_api, test_sandbox |
| M3 multilingual customer | Both eval hooks, chat, slots and follow-up | Case language, revision, draft, Entry | test_language, test_dialogue, test_pilot, test_browser |
| M4 writes | operations.execute and operator verification | Operation, Attempt, Entry | test_operations, test_sandbox |
| M5 desk | cases, claim, reply, release, metrics | Grant, Case owner and milestones | test_desk, test_browser |
| M6 safety | stop, policy.control, grant checks | Contact suppression, Operation, encrypted Entry | test_policy, test_api, test_db, test_dialogue |
| Engineering | [Setup and checks](CONTRIBUTING.md), health probes | Migration, release and [change log](CHANGELOG.md) | Repeat on a clean database before release |

## Deployment trade-offs

The [live service](https://dellivery-ndr-rescue-a0fm.onrender.com/) runs one Docker process on Render Free with a separate Neon Free PostgreSQL database in Singapore. An in-process worker avoids an extra service and shares transactional state with the API. It also stops when the web service sleeps. Database-backed cursors, leases and operations survive replacement. Polling and the first-contact target depend on the process being awake.

Desk filters and metrics read imported data without consuming TMS quota. The current pilot computes aggregates in memory. At higher volumes move filtering and aggregation into SQL, separate the worker and replace the shared desk role with named accounts. The local classifier keeps inference offline but needs reviewed examples for unfamiliar phrases. Deterministic policy and confirmation remain authoritative.

See [workflows and reconciliation](docs/phase-3/workflows.md), [decisions and risks](docs/phase-3/decisions.md), [execution plan](docs/engineering-plan.md) and [deployment](docs/deployment.md). Independent security review and competition acceptance remain open.
