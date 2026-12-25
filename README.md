# Dellivery NDR Rescue

**India AI Open · Forward Deployed Engineer · Build · Phase 2 research and feasibility review · 25 December 2026**

## 1. Executive summary

A failed delivery should lead to one safe customer decision, one verified change in the transport management system (TMS) when authorized, and a clear record for the operations desk. The strongest demonstration is a customer confirming a slot, an acknowledgement going missing and an operator verifying that the courier received exactly one booking.

**Recommendation for review.** One Python application, a durable PostgreSQL record of each case and operation, an explicitly labeled WhatsApp-style web simulation, and one multilingual model for interpretation under deterministic policy. Use the same customer decisions for the web UI and the grading API. Prioritize the working journey and the participant's ability to explain every decision.

**Research status.** All five pilot files were reviewed, the two data files independently recounted and the hosted sandbox exercised on two isolated research tenants. This repository contains sanitized design research only. No application, model evaluation, real customer contact, deployment or competition submission has been made. This is a Phase 2 design recommendation pending review, not the final Phase 3 specification or an implementation guide for a running service.

| Finding | Why it changes the decision |
|---|---|
| A replayed POST returned an old morning slot after the current booking had changed to evening | Verify fresh authoritative state after writes. Never treat a cached success as current truth |
| Concurrent identical booking attempts with one key produced one timeline event in the probe. A different key allowed a second booking | Store immutable intent and stable key before dispatch. Never generate a new retry key |
| Address updates, prepaid switches and opt-outs left their NDR open in our probes | Persist per-case handling and customer suppression independently of open-feed status |
| 613 of 2,000 initial events lack preferred language. 300 test conversations contain only 130 distinct turn sequences | Adapt to the customer's reply, and evaluate unfamiliar wording separately |
| Final delivery and the complete shipment population are absent | Show a provisional corrective-action rate with a clearly defined denominator. Never claim realized savings |

### Research report

| Sections | Document |
|---|---|
| 2 | [TMS capability matrix, actual probes, errors and limits](docs/phase-2/tms.md) |
| 3 | [Data-quality report, field boundaries, gold distributions and evaluation plan](docs/phase-2/data.md) |
| 4–6 | [Models, language strategy, five recovery flows and channel comparison](docs/phase-2/conversation.md) |
| 7 | [Write safety, concurrency, uncertain outcomes, retry decisions and quotas](docs/phase-2/reliability.md) |
| 8, 10, 11 | [Operations workflow, measurement, security and test scenarios](docs/phase-2/operations.md) |
| 9, 12–17 | [Technology comparison, differentiators, decisions, risks and feasibility](docs/phase-2/technology.md) |

Primary references are the [signed-in assignment, rubric and pilot download](https://indiaaiopen.acciojob.com/aiopen/), [TMS reference](https://d2fx6o52qv8n2b.cloudfront.net/), [competition overview](https://acciojob.com/aiopen) and [rules](https://acciojob.com/aiopen/rules). The signed-in assignment governs the scenario. The pack version is v1.1. The public sample problems are excluded. External engineering documentation is linked next to the decisions it informs.

## Proposed system and decision boundaries

The diagram describes responsibilities within **one deployable application**. The model has no TMS credentials or mutation permissions. The persistent database and the external transport system have separate commit boundaries.

```mermaid
flowchart TB
  subgraph Entry["Entry points"]
    Poll["Demo tenant NDR polling"]
    Chat["Web chat simulation"]
    Eval["Two evaluation hooks"]
    Desk["Authenticated ops desk"]
  end
  subgraph App["Single FastAPI application"]
    Scope["Tenant, case, consent and owner checks"]
    Turn["Conversation state and revision"]
    Mask["Local masking and safe context"]
    Policy["Validation and explicit confirmation"]
    Write["Durable operation and reconciliation"]
    Clock["Due reminders and recovery"]
    View["Timeline and metrics"]
    Edge["TMS client and per-key quota"]
  end
  TMS[("TMS sandbox")]
  DB[("PostgreSQL")]
  AI["Structured language interpretation"]
  Poll --> Edge
  Edge -->|NDR facts| Scope
  Chat --> Scope
  Eval --> Scope
  Desk -->|claim or reply| Scope
  Scope --> Turn
  Scope -->|STOP first| Policy
  Turn --> Mask
  Mask --> AI
  AI -->|untrusted proposal| Policy
  Turn -->|local controls| Policy
  Policy -->|authorized change| Write
  Write --> Edge
  Edge <-->|read, write, verify| TMS
  Turn <--> DB
  Write <--> DB
  Clock <--> DB
  Clock --> Scope
  DB --> View
  View --> Desk
  View -->|scoped replies| Chat
  View -->|completed turn| Eval
```

**Data ownership.** The TMS owns shipment facts. PostgreSQL owns local workflow, customer consent restrictions, confirmed proposals, durable operation identity, recovery attempts, sender ownership, timers and delivery history. A provider can interpret a masked turn but cannot create an authoritative business fact.

| Record group | Essential identity and fields | Control |
|---|---|---|
| Tenant and access | Internal tenant reference, protected credential, environment, purpose, expiry, quota history | Demo and grader isolation. No grader-wide background scan |
| Failure and shipment | Tenant, NDR ID, AWB, attempt time, reason, protected shipment context, latest verified snapshot | Unique tenant/NDR, index tenant/AWB, reconcile repeated failures independently |
| Conversation and messages | Opaque ID, case, language, owner, version, turn sequence, sender, protected text and timestamps | One active customer dialogue per case, ordered receipts, explicit ownership |
| Consent and timers | Scoped contact reference, AWB, suppression instant, reason, reminder and handoff due times | One reminder per case, durable suppression before contacting TMS |
| Proposal and operation | Revision, action, normalized fields, confirmation, fingerprint, opaque key, dispatch state, baseline and lease | One confirmed effect per intent, serialize mutations per shipment |
| Evidence and reporting | Operation attempts, timestamps, redacted error class, TMS observations, ownership changes, outcome, cost | Append history by case and actor. Metrics derive from evidence, not raw HTTP counts |

### End-to-end contract

1. Poll and reconcile eligible demo failures. Post the appropriate opener, record first contact and distinguish an unread message from a response. An evaluator can independently initiate one supplied AWB.
2. **POST /api/eval/conversations** takes JSON fields `awb` and `tms_api_key`. Query the specified tenant, resolve that NDR and return `conversation_id` plus `messages`, an array of objects containing `text`. Never substitute a development credential. Require no additional grader-facing login.
3. **POST /api/eval/conversations/{id}/messages** takes `text` and returns `messages` in the same shape after completing the turn, including any required write. Return the current turn's replies. Gate both exact routes by an environment flag enabled for evaluation. No fabricated completion when upstream state is unknown.
4. Apply STOP and ownership checks before inference. Process a correction, request missing information or confirm an authorized proposal. A mere failure reason never authorizes a shipment change. Every action is conditional on the current eligible state.
5. Record intent durably, execute with one key, read back and reconcile. Store the verified result, update the shipment timeline and expose only an authorized receipt. Keep local suppression authoritative even if remote opt-out is pending.
6. Show the case, exceptions and handoff status in the desk. An operator can take control and respond. One reminder followed by desk escalation handles silence. All paths use the same consent rules.

## Scoring and acceptance map

The authenticated checklist specifies independent item credit, a project cap of 100 including up to 30 bonus points, and **50% project plus 50% personal AI walkthrough**. Mandatory work needs live evidence. No points per hidden case or per bonus feature are assumed.

| Requirement | Published core points | Evidence proposed before submission |
|---|---:|---|
| M1 discovery | 10 | Two-page maximum docs/discovery.md covering users, current calls, scope, exclusions, RTO and repeat-attempt KPIs, risks |
| M2 integration | 15 | New-key AWB lookup, page traversal, 429 and 5xx handling, safe repeated calls |
| M3 agent | 20 | All five reasons, four language modes, corrections, dispute, silence, incentives and safe termination |
| M4 write-back | 15 | Before and after TMS observations plus per-shipment timeline, especially lost acknowledgement |
| M5 operations | 15 | Live filtered list, transcript, real two-session takeover, time and outcome metrics |
| M6 safety | 10 | Verified masking and no prohibited promises, persistent STOP behavior and no re-contact |
| Engineering | 15 | Working incognito URL, exact hooks, reproducible setup, tests, diagrams, data model and trade-offs |
| **Core** | **100** | Project points cannot replace the walkthrough |

**Optional priority.** PIN serviceability belongs in address validation even though listed as bonus. Provide Hindi and Tamil script replies. Next evaluate all 300 examples and cost per recovery (G1), then consider limited per-brand policy (G2). Defer outbound voice. Only working live features qualify for bonus consideration.

**Submission constraints.** The dashboard gives **27 Dec 2026 at 23:59 IST**. Target 26 Dec internally because of the earlier rules page. Use the fresh public repository, keep genuine commits and no secrets in history. Before submission add the actual README setup, environment example, test access, feature status, AI usage log and ARCHITECTURE.md reflecting the running system. Submit the final GitHub and live URLs and three accurate lines within 600 characters. Links lock. Keep deployment usable independently through 31 Jan 2027. Do not attest to incomplete work.

**Walkthrough preparation.** Personally complete the required single-session camera and microphone walkthrough via the organizer invitation. Prepare a real incident trace for a wrong booking. Explain immediate containment, the customer's original decision, slot interpretation, operation key, read-back, whether one or two effects occurred, operator correction and regression test. Do not claim an undocumented undo. Discuss first-week response latency, handoffs, safety, confirmed changes and cost, then distinguish the four-week business goals. Preserve a real example of AI assistance and how it was checked.

## Phase 2 completion gate

| Decision | Recommendation |
|---|---|
| A. Stack | Python 3.12, FastAPI, Pydantic, SQLAlchemy, PostgreSQL, HTTPX, Jinja2, CSS and light JavaScript, pytest. Railway with always-on compute if approved |
| B. Fit | One service and one durable store meet shared evaluation, asynchronous scheduling, ownership and audit needs within a tight solo build |
| C. TMS | Per-key budget, paginated polling, exact tenant lookup, bounded retries, current-state verification |
| D. Duplicate prevention | Immutable confirmed proposal, database uniqueness, one persistent TMS key and reconciliation of unknowns |
| E. AI | One structured multilingual interpreter with no write tools. Sarvam-105B conversations is the first candidate to validate |
| F. Languages | Adapt from preference, script, human selection and the current turn. Confirm in English, Hindi, Roman Hinglish or Tamil |
| G. Channel | Explicitly labeled WhatsApp-style browser simulation |
| H. Desk | Filtered queue, transcript, owner, consent, operation state, verified timeline, takeover and auditable metrics |
| I. Biggest risks | Duplicate writes, privacy or consent breaches, misinterpreted intent, unavailable grading routes and sender races |
| J. First build after approval | Establish deployment and discovery scope, then prove one fresh-key booking through both hooks under simulated lost acknowledgement |
| K. Unverified | Account access, model quality and budget, replay retention, timing, true delivery denominators and commit-day interpretation |
| L. Readiness | Ready for Phase 3 design review. No automatic transition or implementation |

**AI assistance record.** AI assisted with technical research, reading the brief, aggregate data analysis, sandbox experiments and drafting this review. The participant should verify the decisions and test the eventual application independently. No model performance or product reliability result has been inferred from documentation alone.
