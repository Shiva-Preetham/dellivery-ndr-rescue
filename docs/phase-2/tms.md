# 2 · TMS capability and evidence record

**25 December 2026 · Research probes only.** Source [official sandbox reference](https://d2fx6o52qv8n2b.cloudfront.net/) and the [participant brief](https://indiaaiopen.acciojob.com/aiopen/). The former was read directly. Two fresh isolated sandbox tenants, synthetic names, no production or evaluator keys. The credentials were held in temporary local protected storage and removed after the checks. There is no documented tenant deletion or key revocation endpoint. No webhook registered, load test, induced server outage or deliberate rate-limit violation.

**Critical observation.** A previously successful booking was replayed with its original key after a different booking. That POST returned 200 and the **old morning** slot. A fresh shipment GET still showed **evening**. Replaying the key prevents a repeated effect in this test, but its response can describe history. Do not announce success from a POST alone.

### Capability matrix

Paths below follow the root URL. D = documented, O = observed in this sandbox session. Observations describe samples, not guarantees. Body fields are named rather than populated with raw records.

| Capability | Endpoint | Method | Input | Output | Limitations |
|---|---|---|---|---|---|
| Reference | / | GET | None | Plain text API summary | D/O. No published full OpenAPI schema here |
| Development tenancy | /v1/sandbox/tenants | POST | name | 201, tenant_id, api_key, ndr_events | D/O. 2,000 seeded for test tenant. Keep secret, never provision on evaluator calls |
| Authentication | Protected /v1 operations | All | Authorization with Bearer credential | O missing auth 401 UNAUTHORIZED | D quota 30 requests/min/key. Ownership is key-specific. No documented refresh, TTL or sharing semantics |
| NDR feed | /v1/ndr | GET | status open or closed, page starting 1, per_page 50 | 200, data array, page, per_page, total, next_page | D/O. Follow next_page until null. No proven snapshot or ordering guarantee |
| Single NDR | /v1/ndr?awb={awb} | GET | Tracking number (AWB), tenant key | O same wrapper, zero or one item in probes, detail row included status | Even with status=open an AWB lookup returned a closed row. Check the row and fresh shipment |
| Shipment and audit | /v1/shipments/{awb} | GET | AWB | 200, awb, brand, status, payment_mode, cod_amount, address, next_attempt, opted_out, timeline | O timeline entries have at, event, detail. No observed operation key or conditional version field |
| New attempt and note | /v1/shipments/{awb}/reattempt | POST | date YYYY-MM-DD, slot morning/afternoon/evening, note | O 200 REATTEMPT_SCHEDULED, next_attempt.date and slot, timeline event of same name | D IST today through +3 inclusive except Sunday. Note appeared in timeline detail. No independent notes route documented |
| Address correction | /v1/shipments/{awb}/address | POST | line1, landmark, city, pincode | O 200 ADDRESS_UPDATED in timeline and address fields on read | Shipment remained NDR and event open. Check all four fields, no implicit booking |
| Switch payment | /v1/shipments/{awb}/payment-mode | POST | mode prepaid | O 200 PREPAID_PENDING, payment_link present on write, PAYMENT_LINK_SENT event | Remained NDR/open. Link dispatch does not prove payment. Never log or invent link |
| Return | /v1/shipments/{awb}/rto | POST | reason | O 200 RTO_CONFIRMED in status and timeline | Closed NDR observed. No documented reversal |
| Suppress | /v1/shipments/{awb}/opt-out | POST | Empty JSON object | O 200 opted_out true, CUSTOMER_OPTED_OUT event | Still NDR/open. AWB endpoint does not establish customer-wide scope |
| PIN validation | /v1/pincodes/{pincode} | GET | PIN string | O 200 pincode, valid, serviceable | Both booleans must pass. No city match proven by these fields |
| Webhook registration | /v1/webhooks | POST | url | D ndr.created notifications, acknowledgement shape unknown | Untested. No documented signature or guarantee. Kick-off warns of drops. Omit for pilot |
| Fresh test case | /v1/sandbox/ndr | POST | reason_code, language, customer_name | O 201 NDR event with new awb and ndr_id | Test tenant only. Created AWB differed in shape from seeded AWBs |

**NDR event fields observed.** ndr_id, awb, brand, reason_code, courier_remark, attempt_no, attempted_at, payment_mode, cod_amount, customer, address and items. The listing lacked status in the rows inspected. The AWB query included it. A successful reattempt response contained awb, status, next_attempt, address, payment_mode, payment_link and opted_out. Different routes may vary. Parse required evidence for each action and tolerate extra fields. Date, slot and audit details must be checked independently.

### Probe log and consequences

| Experiment | What happened | Decision |
|---|---|---|
| Feed navigation | Page 1 of seeded feed returned total 2,000 and next_page 2. Page 2 contained 50 rows and pointed to 3. A later stable open feed had 50 rows on page 40 with null next_page | Exercise 0, 49, 50, 51 and mutating feed sizes offline. Do not infer completion just because a page is full |
| Missing or isolated | Unknown AWB query gave 200 with empty data. Well-shaped unknown shipment and tenant A test AWB queried with our tenant B key gave 404 NOT_FOUND. A malformed route also gave 404 with different message | Never fall back to demo data, never enumerate other tenants. One isolated check does not certify full authorization |
| PINs | Five digits gave false/false. 000000 gave true/false. 560038 gave true/true. Unsupported address returned 422 NOT_SERVICEABLE | Validate format and both flags before submission. A lookup outage is distinct from rejection |
| Calendar | Sunday 27 Dec returned 422 SUNDAY. Day +4 returned 422 BAD_DATE. Unsupported slot returned 422 BAD_SLOT | Check live IST calendar again before dispatch. No silent substitution |
| Identical retry | Two sequential reattempt POSTs with same body and Idempotency-Key gave 200 twice and only one booking event | Keep one stable opaque key per immutable operation |
| Changed body, same key | Sending evening under an already used morning key returned 200 with morning. No new event | Enforce immutable request content locally. A stale key can mask a new intent |
| Concurrent dispatch | Two parallel same-key, same-body POSTs on a second tenant shipment both returned 200, with one scheduling event | Evidence for the tested case only. Local serialization remains necessary |
| Simulated lost acknowledgement | Intentionally discarded a POST response locally, checked TMS, retried the same key, then checked again. One event and one morning slot | This simulates an unavailable result. No real socket break or server crash was induced |
| Stale state and new key | On that booked shipment, sending evening with a fresh key returned 200 and created a second booking event. Replaying the original key returned old morning while GET showed evening | Never mint a fresh key when uncertain. Existing booking changes require a new consent decision and ops review in this pilot |
| Intermittent failures | Observed 500 INTERNAL with upstream timeout on GET. A subsequent read of the prepaid shipment showed the pending mode and sent event | A 500 does not establish whether a mutation happened. Timeout before or after commit must be simulated separately |
| Throttling | 429 with Retry-After is documented. No live 429 measured | Budget all requests per credential. Simulate throttling locally. Never assume exact window implementation |

**Open questions.** Idempotency retention, scope across routes and tenants, payload comparison guarantees, visibility lag, duplicate webhook delivery, refund or cancellation APIs beyond RTO, and request timeout limits were not established. No generic delivery note editor, key lookup, compare-and-set or automatic rollback should be assumed. No claim of exactly-once external execution follows from these tests.
