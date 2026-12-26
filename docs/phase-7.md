# Phase 7 · Public release evidence

**26 December 2026, IST** · [Open the simulator](https://dellivery-ndr-rescue-a0fm.onrender.com/) · [Desk](https://dellivery-ndr-rescue-a0fm.onrender.com/ops) · [Reproduce the HTTPS checks](deployment.md#verify-from-a-clean-client)

Render built the root Dockerfile from main at 0573142. The next release, f24f3fd, added a verification client and CI coverage without changing the application. The [GitHub Actions run](https://github.com/Shiva-Preetham/dellivery-ndr-rescue/actions/runs/51959776050) passed. Both the web service and the separate database use free plans in Singapore.

## Sandbox recovery

The [earlier HTTP 500 incident](phase-6.md) affected new tenants and writes. Later the same hosted TMS accepted a fresh tenant and all six integration cases. The provider's cause is unknown. No fallback recorded synthetic success. Three historical local proposals remained unverified on a read-only check. One shipment had a different booking and two showed no additional booking. The check did not resend those requests.

Three different runs checked the boundary.

1. **Local API, hosted TMS.** The opt-in [sandbox test](../tests/test_sandbox.py) passed. It discarded the first successful acknowledgement locally, repeated confirmations and checked one ledger operation, one matching event and the resulting shipment for each case.
2. **Public API, hosted TMS.** A separate tenant supplied six distinct open shipments. An external HTTP client used both official POST routes over HTTPS and read the TMS directly. For the five proposals the expected event count was zero before confirmation. A repeated confirmation left exactly one matching event. STOP took effect immediately. No browser session, demo credential or operator login was used for grading.
3. **Public browser, demo TMS.** Fresh Chrome contexts ran the five customer paths and opt-out. The authenticated desk returned six successful operations across those cases. Dashboard totals below are observations of synthetic activity.

| Scenario | Public customer test | Independent evaluator read-back |
|---|---|---|
| Unreachable | Telugu picker, reload proposal, confirm and inspect the desk timeline | Requested date and morning window scheduled once |
| Address | Hindi UI, synthetic street, landmark and serviceable PIN | Address fields matched, one update |
| Refusal | Hinglish return request and confirmation | Return confirmed once |
| Future date | Tamil evening request on an eligible day | Matching evening booking scheduled once |
| COD | Telugu online-payment request | One payment link event and PREPAID_PENDING. Collection remains unverified |
| STOP | English opt-out, reload with composer disabled | Opt-out flag true, one event after a further confirmation |

The browser and evaluator used different shipments and booking windows. A verified TMS change does not establish delivery or cash recovery.

## Additional checks

| Check | Observation |
|---|---|
| HTTPS and privacy | Health, readiness, public screens and JS loaded. Anonymous chat and operator data requests returned 401. Missing evaluator fields returned 422 and an invalid conversation returned 404 |
| Request replay | Reusing a Telugu slot selection request ID preserved the proposal version |
| Human support | A customer requested help. A separate operator claimed the case, sent an approved Telugu reply and released it. The browser received the message. Revoked access returned 401 |
| Queue | Imported count grew from 50 to 1,918 during testing. The live desk showed posted and suppressed rows, resolved filtering, page navigation and verified timelines. Five resolved cases included one return. The six tested operations had no failed or uncertain entries |
| Timing | During a page import the live Overdue filter exposed unposted rows. The first clock moved from 9,076m 53s overdue to 9,076m 54s without a reload. Historical events can already be late at import. This test shows the timer working and does not establish an on-time contact rate |
| Local regression | 70 passed, one live test skipped and then passed separately. Five browser tests and the private 300-example replay were included. Ruff lint and formatting passed. Alembic found no drift. Starlette issued a TestClient deprecation warning |
| Scope | Participant-supplied examples use a fixed Monday and controlled transport. No hidden-test result, business lift, guaranteed uptime or competition score is inferred |

## Review in a fresh browser

Open the root link and choose a scenario and language. Use only invented details. Check the proposed change before confirming. In a second chat choose support, or use a separate shipment to test opt-out. The demo uses real sandbox writes. Each new chat consumes an unused example. See [configuration and test logins](../CONTRIBUTING.md) for private desk access and the [exact evaluator contract](phase-3/api.md#evaluator-boundary) for organizer-provided keys.

The [deployment guide](deployment.md) covers cold starts, paused jobs, quotas and read-only recovery. The signed-in [participant portal](https://indiaaiopen.acciojob.com/aiopen/) controls the submission form. Only the participant can attest to their work and complete the walkthrough.
