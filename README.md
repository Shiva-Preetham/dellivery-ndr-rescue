# Dellivery NDR Rescue

**India AI Open · Forward Deployed Engineer · Build** · Phase 5 local review

When a delivery fails, a customer can choose a new window, fix an address, confirm a return, request online payment or stop messages. The desk can take over a chat and inspect every attempted change. A customer sees a successful change only after a fresh shipment read verifies it.

**Current release gate · 26 December 2026.** Local tests passed. The hosted sandbox served shipments but returned HTTP 500 during the latest tenant creation and booking checks. Affected cases are in review. Hosted write acceptance needs a new passing run. No public deployment or competition submission is claimed.

## Try it locally

Follow [Windows setup, configuration and tests](CONTRIBUTING.md) for Python 3.12, uv, PostgreSQL and a private synthetic TMS tenant. After configuration:

```powershell
uv sync --frozen
uv run alembic upgrade head
uv run uvicorn app.main:app --host 127.0.0.1 --port 8765 --no-access-log
```

- Open [customer chat](http://127.0.0.1:8765/chat). No customer login. Choose Customer unreachable, Telugu and Start conversation. Pick a delivery slot, reload and inspect the proposal. Confirm only on the synthetic tenant. A failure leaves the action under review.
- Open [operations](http://127.0.0.1:8765/ops) in a separate session with the private OPS_PASSWORD. No username. Filter on the four-character shipment suffix, check brand and state, and open its timeline. Read the operation attempts before using Check TMS again. That control can only read.
- Start a second chat and choose Human support. Filter Waiting on the desk, take over, select an approved localized reply and send it. Verify the same message in the customer view. Release returns to waiting. STOP blocks automated and human messages.
- [Evaluator contracts](docs/phase-3/api.md) require EVAL_ENABLED and a separate sandbox key. Both POST hooks use the same decision and write services as the simulator. Never include secrets in issues or screenshots.

## Product status

| Area | Implemented | Limits |
|---|---|---|
| Intake | Poll open NDRs, resume pages, targeted shipment lookup, per-tenant budget | Offset changes rely on rescanning. Old events can already be late |
| Chat | Responsive WhatsApp-style simulation, timestamps, typing, language selection, confirmations, STOP and support | Synthetic browser channel only |
| Intelligence | English, Hindi, Hinglish, Tamil and Telugu. Local character n-gram classifier, direct rules and approved copy | Limited vocabulary. No external LLM, speech or open-ended translation |
| Recovery | Five reasons, validated delivery picker, serviceability check, consent, immutable keys and read-back | Unknown effects remain under review. No claim of physical delivery |
| Desk | Live first-contact queue, filters, claim/reply/release, audit stream, metrics | One demo operator role, approved replies, heuristic masking and pilot-sized queries |
| Storage | PostgreSQL, Alembic, tenant constraints, encrypted bodies, grants and restart recovery | Requires stable key and backup controls. No production identity enrollment |

## Verification record

| When | Evidence | Result |
|---|---|---|
| 25 Dec · 6579911 | Hosted TMS through the two evaluation routes, six distinct shipments | All five reasons plus STOP verified with one matching effect each after repeat confirmations |
| 26 Dec · 0e5b585 | Local PostgreSQL, browser and regression suite, live mutation switch off | 46 passed, one opt-in live test skipped, one Starlette TestClient deprecation warning |
| 26 Dec · same run | Private public-example replay inside one of those tests | 300 of 300 outcome checks with simulated transport, Monday anchor and controlled clock. These examples informed development. No hidden-test or general accuracy claim |
| 26 Dec | Three Chrome tests with fixture transport | Mobile Telugu confirmation across reload, multi-session takeover and timer, language switching through all five picker locales |
| 26 Dec | Local server using the demo tenant | Imported TMS pages, persisted a Telugu proposal, showed unverified write attempts on the desk, delivered a Telugu operator response across sessions |
| 26 Dec | Separate repeat of hosted test with a simulated lost acknowledgement added | Blocked at tenant creation with HTTP 500 before acknowledgement loss could run. Independent booking attempt returned 500 twice with unchanged reads. Lost acknowledgement and delayed recovery passed in controlled tests |
| 26 Dec | Ruff, lockfile and Alembic checks | Clean lint, consistent lock and no model drift |

## Engineering and AI usage

[Architecture](ARCHITECTURE.md) · [Client discovery](docs/discovery.md) · [Phase 2 research](docs/phase-2/overview.md) · [Execution plan](docs/engineering-plan.md) · [Decisions](docs/phase-3/decisions.md) · [Deployment](docs/deployment.md) · [Change history](CHANGELOG.md)

AI assistance was used for research, pilot analysis, design, code, multilingual copy, test construction, sandbox experiments, browser checks and documentation. The runtime classifier is local. The starter archive and its gold labels are excluded from the product. See the [official participant portal](https://indiaaiopen.acciojob.com/aiopen/), [sandbox reference](https://d2fx6o52qv8n2b.cloudfront.net/) and [competition rules](https://acciojob.com/aiopen/rules). Participant review and the personal walkthrough remain independent requirements.
