# Phase 6 · release evidence

26 December 2026 · IST. **Historical incident.** Hosted writes were blocked during Phase 6. [Phase 7 verification](phase-7.md) subsequently passed on new sandbox shipments. Earlier uncertain operations retain their own evidence.

## What changed

The final local command on 082b128 passed 68 tests in 39.99 seconds, including five Chrome tests and a 300-example offline replay. One hosted test was excluded and run separately. It failed at tenant creation. A Starlette TestClient deprecation warning remains. Ruff formatting, linting, Alembic drift and the [Linux release workflow](https://github.com/Shiva-Preetham/dellivery-ndr-rescue/actions/runs/51928308625) passed. No hosted score is inferred from these results.

| Commit | Scope | Evidence |
|---|---|---|
| 040586e | Bounded TMS recovery | Eight transport fault cases use the evaluator HTTP boundary, real PostgreSQL and a controlled HTTPX transport |
| c309df7 | Portable image and continuous integration | Linux build, non-root operation, empty migration path, static and page probes on a read-only filesystem |
| 370ed1c | Public configuration guardrails | Invalid origins, failed login responses, secure cookies, headers, request sizes and rate limits |
| 8e155ee | All five browser journeys | One scenario per language in Chrome, malformed row handling, an externally closed shipment and UI refresh recovery |
| b1e0596 | Restart | Two independent Uvicorn processes with the same database. Grant, proposal and sequence survive. Replaying the same request produces no new effect |
| 836d4d0 | Read-only deployment checks | `python -m app.preflight --local` succeeded using the existing demo tenant. Schema, decryption, NDR feed, targeted lookup and shipment identity checked |
| 082b128 | Localized outage UX | A browser survives three controlled 500s and a reload in Telugu. Review state remains visible with no stale confirmation button |

See [continuous integration](https://github.com/Shiva-Preetham/dellivery-ndr-rescue/actions/workflows/verify.yml) and [testing instructions](../CONTRIBUTING.md). The workflow never needs the starter archive, a sandbox key or repository write permission. It runs the browser and database suites, builds the Docker image and tests a local container only.

## Hosted incident and recovery

The [official sandbox](https://d2fx6o52qv8n2b.cloudfront.net/) documents the fixed origin, bearer authentication and 30 calls per key per minute. Its public reference was readable. The earlier six-shipment run succeeded on 25 December. This does not establish current availability.

- 26 December around 14:49. Direct PowerShell POST to /v1/sandbox/tenants with JSON containing only a synthetic name returned 500, code INTERNAL and message “Unexpected error”. This request used neither FastAPI nor an existing credential. The independent HTTPX test also returned 500 at tenant creation.
- The existing demo tenant yielded 2,000 distinct seeded shipments. A targeted NDR read matched each of two earlier held bookings. Both read-only checks still showed zero additional booking events and no matching target. No new key or booking was sent for either.
- At 14:56 a customer in Chrome selected a valid future slot in Telugu for another synthetic shipment. The application received HTTP 500 from the reattempt endpoint three times. It recorded an unchanged authoritative read after each attempt. The desk showed TMS_500, REVIEW and no verified outcome.
- Independent reproductions establish that the failure occurs outside the application boundary. The underlying service cause is unknown. No private data or third-party diagnostics are included in this repository.

**Recovery conditions.** For a new submission of a confirmed change, a 5xx or transport failure may be retried at most twice, with exponential jitter and the same persisted body and key, only after unchanged evidence. An acknowledged, conflicting or malformed response cannot trigger a blind repeat. Exact shipment state and a delta of one expected event are required. A held operation is subsequently read-only. STOP blocks local contact immediately even if the upstream opt-out cannot be verified. Resolve outstanding operations with the sandbox owner if they remain unchanged. Do not manually rebook an ambiguous shipment.

When the service recovers, run the opt-in test in [CONTRIBUTING](../CONTRIBUTING.md). It provisions an isolated tenant, drops the first successful acknowledgement locally, checks all five reasons plus STOP, repeats confirmations and checks the live timeline. Then use two fresh browser sessions on the approved HTTPS deployment and verify the final shipment again. A previous successful result is insufficient.

## Release checklist

- Review the deployed commit, [Docker instructions](deployment.md), health probes, secret storage, stable hostname, foreground job progress, request logs and grader isolation.
- Verify incognito access to the public URL, the staff login supplied privately, the two grading hooks and a confirmed write. Keep the app reachable through the required judging window. Record the deployed revision and URL outside the private starter material.
- Check the [participant dashboard](https://indiaaiopen.acciojob.com/aiopen/) before submission. The previously observed signed-in deadline and [public rules](https://acciojob.com/aiopen/rules) disagree by one day. Plan against the earlier 26 December 23:59 IST time unless the organizers clarify it. No links have been submitted. The candidate must complete the personal walkthrough independently.
- Runtime uses local inference with fixed responses. Human replies are operator-selected approved messages. This pilot has no production identity enrollment, real WhatsApp account or full PII redaction guarantee. Use synthetic sandbox records only.
