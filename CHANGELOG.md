# Engineering log

## 25 December 2026

- Rechecked the initial documentation-only repository and recorded the execution plan.
- Selected Python 3.12 with uv locking, PostgreSQL and isolated test data. Prepared a private local configuration and an unprivileged application role on a separate development cluster. No existing cluster settings were changed.
- Applied the initial Alembic migration on two local PostgreSQL databases. Schema drift check clean. Storage, rollback, immutable payload and competing-operation constraints passed one integration test.
- Five tests passed. Verified an isolated sandbox tenant returned 50 events, next page 2, and a matching open NDR and shipment. Added explicit handling of 429, transient GETs and uncertain writes.
- Eight tests passed. Independently checked pilot address components, relative slots on a Monday test clock and final affirmative turns against the supplied data. Full conversation behavior still requires testing.
- Eleven tests passed including concurrent callers with lost acknowledgement, stale success and restart after an expired dispatch lease. Unknown work is verified without inventing a new booking key.
- Added a local character n-gram classifier, typed decisions and reviewed-response templates. Nineteen tests passed across modules. Sports questions mentioning today exposed false date extraction. Added a topic guard and retested. No external inference credential was available.
- 26 passing tests. Added durable dialogue, per-contact STOP, correction handling and end-to-end service tests with PostgreSQL and an isolated transport double. No live writes claimed from these tests.
- 28 default tests passed, plus 300 of 300 public outcome checks with an offline TMS double and fixed legal dates. Includes one reminder then desk handoff, two-agent claim contention and human replies. The replay informed development and is not a blind benchmark.
- Added evaluator, chat and operator endpoints, protected browser mutations, health probes and job lifecycle. Passed 30 local tests with the private pilot excluded.
- Passed an opt-in hosted TMS run through the evaluator routes. Six separate shipments, repeat confirmations, one matching event and matching shipment state each.
- Fixed mixed deadline sorting, added shipment suffix filtering and made abandoned ownership reclaimable without reviving automation. Passed 31 local tests.
- Added the simulator, persistent message history, five-language slot controls, human support and opt-out. Chrome checked a Telugu draft across reload and one confirmed write with fixture transport.

## 26 December 2026

- Added desktop and mobile desk views, filters, contact timing, guarded replies, read-only verification and metrics. Two Chrome tests passed including delivery of the operator reply in a separate session.
- Rejected stale cross-tab actions including STOP. Kept historical posts in the audit stream and start silence timers for old synthetic backlog at first view. New live cases use posting time. 32 local tests passed.
- Added backoff before same-key retry, delayed read-only recovery and a regression test for one durable late receipt. 33 default tests passed. Hosted retest with simulated lost acknowledgement blocked by tenant provisioning HTTP 500. A separate real POST returned 500 twice, with two unchanged reads and an honest review state.
- Added negation, competing action and STOP precedence tests. Filtering by authored terms exposed three Tamil prepaid misses. Added support for the inflected word and reran the pilot. 43 tests passed including Chrome and 300 example outcomes. Live test excluded.
- Documented implementation differences from the original schema and API proposals, recorded tradeoffs and risks and parsed 18 Mermaid diagrams across the repository.
- Added PowerShell setup, variable reference, deployment and rollback checks and a milestone tracker with remaining gates. Parsed the PowerShell blocks and checked dependency lock consistency.
- 46 tests passed including three Chrome flows and private replay. The separate hosted test is still blocked. A second live browser check used an imported demo shipment and confirmed the operator reply reached the Telugu customer session.
- Published example journeys, test evidence, failure disclosures and AI usage. Checked links across 18 Markdown files and parsed 20 Mermaid diagrams.
- Phase 6. Preserved sanitized upstream status, bounded transient retries to three identical sends with exponential jitter and fresh evidence checks. An ACK or conflict can trigger a second read only. Eight evaluator-to-HTTP failure modes passed in a 50-test local run.
- Added an allowlisted Docker context, locked production dependencies, container readiness and a GitHub workflow for PostgreSQL, browser and image checks. No hosted TMS credentials or deployment steps in CI.
- Added production configuration checks and privacy headers on refusals, limited mutation traffic and preserved STOP priority. Eight release guard tests passed. Initial Linux release workflow passed, including a read-only container startup and database checks.
- Chrome completed each recovery type in a different language against controlled transport. Fixed stalled feed pages, stale restarts after an external change, expired UI controls and release of a late-resolved case. 60 default tests passed.
- Verified the same session cookie, ordered transcript, pending confirmation and request deduplication after replacing Uvicorn. Rechecked two held bookings without resending. A fresh live browser booking returned three TMS 500s and three unchanged reads and stayed in review.
- Checked guarded release settings, migration revisions and credential decryption. The local preflight passed real feed, NDR and shipment consistency checks without a TMS write.
- Verified that a persistent 500 leaves one stable key across three attempts, a localized Telugu review after reload, no active confirm button and an accessible opt-out. Removed the duplicate overlay from this flow.
- 68 tests passed locally with 300 public example outcomes, five Chrome tests and a process restart. Linux CI passed on 082b128. Final hosted tenant provisioning still returned 500. Verified 19 Markdown files and 20 diagrams.
- Phase 7. Added opt-in migrations before serving on the host port and use Render’s external URL if PUBLIC_ORIGIN is absent. All 11 release tests passed.
- Deployed 0573142 on Render Free with Neon. Verified HTTPS, readiness, Telugu draft replay, handoff and session revocation. A new live TMS tenant passed all six local integration checks including the discarded acknowledgement.
- Updated the deployment and architecture guides for the running service, documented startup variables and checked all 11 release tests.
- Passed independent hosted evaluator and browser runs across five reasons and STOP. Checked the live overdue timer, filters, timeline and pagination. Verified 64 local references in 20 Markdown files.

## 27 December 2026

- Reconciled stale pre-deployment status lines in `docs/engineering-plan.md`, `docs/deployment.md` and `docs/phase-3/decisions.md` with the Phase 7 Render Free and Neon Free deployment evidence. No application code changed.
