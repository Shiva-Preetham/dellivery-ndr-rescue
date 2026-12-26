# Conversation and recovery paths

## Language and shared entry

```mermaid
flowchart LR
  Turn[UTF-8 turn] --> Controls[STOP, help and safety]
  Controls --> Detect[Script and Roman cues]
  Detect --> Locale[Manual or inferred locale]
  Controls --> Extract[Rules and typed fields]
  Extract -->|no direct decision| Model[Local character n-grams]
  Model -->|weak match| Clarify
  Model -->|candidate| Rules[Shared policy]
  Extract --> Rules
  Rules -->|incomplete| Clarify
  Rules -->|complete| Proposal
  Proposal --> Render
  Clarify --> Render
  Locale --> Render[English, Hindi, Hinglish, Tamil or Telugu]
```

Manual language selection persists on the case. Otherwise start from the customer preference or English. Native scripts and common Roman cues such as kal subah and repu morning can switch a reply. Inconclusive language keeps the prior selection. The draft remains in language-independent fields. The model uses the best cosine similarity per class from authored character 2–4 grams. Below 0.36 or with less than 0.06 separation it abstains. These are engineering thresholds, not calibrated probabilities. Only reviewed terms reach that classifier. No external model calls. A model guess cannot serve as consent. A customer can change language and review the same proposal. Free-form translation is outside this pilot.

```mermaid
sequenceDiagram
  participant C as Customer or evaluator
  participant A as API
  participant T as TMS
  participant DB as PostgreSQL
  C->>A: Evaluator key and AWB, or simulator choice
  alt Evaluator
    A->>T: Exact NDR and shipment reads
    T-->>A: Tenant-specific evidence
  else Simulator
    A->>DB: Claim unused synthetic case from paged feed
  end
  A->>DB: Bind capability, check contact and store opener once
  A-->>C: Scoped chat or silence if suppressed
  C->>A: Text, slot choice or decision
  A->>DB: Lock case and contact, verify current proposal
  A-->>C: Localized clarification, proposal or verified result
```

## Five recovery paths

Each diagram shows the affirmative branch. A revision supersedes consent. A refusal to confirm discards the proposal. Uncertain external outcomes follow the shared reconciliation path below.

### Customer unreachable

```mermaid
sequenceDiagram
    participant C as Customer
    participant D as Dialogue
    participant P as Policy and language
    participant O as Operation service
    participant T as TMS
    D->>C: Which day and window work?
    C->>D: Monday afternoon
    D->>P: Interpret, extract fields
    P-->>D: Validate day and window
    alt Missing or invalid
      D->>C: Ask for correction without a write
    else Valid draft
      D->>C: Review date and afternoon
      C->>D: Confirm current proposal
      D->>O: Lock, audit consent, commit intent
      O->>T: Fresh preflight then POST reattempt
      O->>T: GET shipment
      T-->>O: Check status, next_attempt and one booking
      O-->>D: Commit timeline and verified receipt or review
      D-->>C: Only if verified, scheduled attempt
    end
```

### Address issue

```mermaid
sequenceDiagram
    participant C as Customer
    participant D as Dialogue
    participant P as Policy and language
    participant O as Operation service
    participant T as TMS
    D->>C: House, street, landmark and PIN?
    C->>D: Address and PIN, then any corrections
    D->>P: Interpret, extract fields
    P-->>D: Carry forward valid fields and shipment city, check PIN serviceability
    alt Missing or invalid
      D->>C: Ask for correction without a write
    else Valid draft
      D->>C: Review line, landmark, city and PIN
      C->>D: Confirm current proposal
      D->>O: Lock, audit consent, commit intent
      O->>T: Fresh preflight then POST address
      O->>T: GET shipment
      T-->>O: Check all four fields and one address event
      O-->>D: Commit timeline and verified receipt or review
      D-->>C: Only if verified, address updated
    end
```

### Customer refused

```mermaid
sequenceDiagram
    participant C as Customer
    participant D as Dialogue
    participant P as Policy and language
    participant O as Operation service
    participant T as TMS
    D->>C: Keep the order or return it?
    C->>D: Explicit return request
    D->>P: Interpret, extract fields
    P-->>D: Disambiguate denial and return, disallow incentives
    alt Missing or invalid
      D->>C: Ask for correction without a write
    else Valid draft
      D->>C: Review return order
      C->>D: Confirm current proposal
      D->>O: Lock, audit consent, commit intent
      O->>T: Fresh preflight then POST rto
      O->>T: GET shipment
      T-->>O: Check RTO_CONFIRMED and one return event
      O-->>D: Commit timeline and verified receipt or review
      D-->>C: Only if verified, return recorded
    end
```

### Future delivery

```mermaid
sequenceDiagram
    participant C as Customer
    participant D as Dialogue
    participant P as Policy and language
    participant O as Operation service
    participant T as TMS
    D->>C: Choose a day and time
    C->>D: Slot choice or free text
    D->>P: Interpret, extract fields
    P-->>D: Validate IST today to plus three, exclude Sunday
    alt Missing or invalid
      D->>C: Ask for correction without a write
    else Valid draft
      D->>C: Review exact calendar date and window
      C->>D: Confirm current proposal
      D->>O: Lock, audit consent, commit intent
      O->>T: Fresh preflight then POST reattempt
      O->>T: GET shipment
      T-->>O: Check current booking plus one matching event
      O-->>D: Commit timeline and verified receipt or review
      D-->>C: Only if verified, scheduled attempt
    end
```

### COD not ready

```mermaid
sequenceDiagram
    participant C as Customer
    participant D as Dialogue
    participant P as Policy and language
    participant O as Operation service
    participant T as TMS
    D->>C: Switch to online payment?
    C->>D: Request prepaid
    D->>P: Interpret, extract fields
    P-->>D: Require COD at preflight
    alt Missing or invalid
      D->>C: Ask for correction without a write
    else Valid draft
      D->>C: Review change from cash to prepaid
      C->>D: Confirm current proposal
      D->>O: Lock, audit consent, commit intent
      O->>T: Fresh preflight then POST payment-mode
      O->>T: GET shipment
      T-->>O: Check PREPAID_PENDING and one link event
      O-->>D: Commit timeline and verified receipt or review
      D-->>C: Only if verified, link sent, payment pending
    end
```

### Opt-out

```mermaid
sequenceDiagram
  participant C as Customer
  participant D as Dialogue
  participant DB as PostgreSQL
  participant T as TMS
  C->>D: STOP in any owner mode
  D->>DB: Suppress contact, clear draft, queue opt-out
  D->>T: Preflight, opt-out if needed, read again
  D->>DB: Record evidence or unresolved remote state
  D-->>C: Inline local acknowledgement or stopped screen
  C->>D: Subsequent message
  D->>DB: Check suppression and emit nothing
```

### Human escalation

```mermaid
sequenceDiagram
  participant C as Customer
  participant D as Dialogue
  participant DB as Case and entries
  participant O as Desk
  C->>D: Request help
  D->>DB: Waiting, clear draft, record request
  D-->>C: Handoff acknowledgement
  O->>DB: Claim current version under lock
  DB-->>O: Owner or conflict
  C->>D: Another message
  D->>DB: Store inbound, suppress automation
  O->>DB: Check owner, consent and approved reply
  DB-->>C: Chat refresh shows operator message
  O->>DB: Release to waiting, no automatic restart
```

A silent case gets one reminder at 30 minutes after posting and a waiting handoff at 60 minutes by default. For already late historical demo imports the follow-up clock starts on first assignment. Original first-contact times remain visible. The timer worker operates on the demo tenant. The evaluator path is synchronous and has no push channel.

### Unclear or unsupported

```mermaid
sequenceDiagram
  participant C as Customer
  participant D as Dialogue
  participant P as Language and policy
  C->>D: Conflicting preferences or incentive request
  D->>P: Check controls, safety and intent
  P-->>D: Ambiguous, redirect, or unsupported promise
  D->>D: Invalidate draft and record clarification
  D-->>C: Ask for one choice or decline incentive
  Note over D,P: No shipment mutation
```

Abuse closes politely with support available. Unknown wording, conflicting dates and invalid PINs cannot trigger automatic dispatch. A revised date needs a fresh confirmation.

## Write-back and failures

```mermaid
sequenceDiagram
  participant D as Dialogue
  participant DB as PostgreSQL
  participant W as Operation service
  participant T as TMS
  D->>DB: Lock case, contact and shipment identity
  D->>DB: Commit frozen body, revision and key
  W->>DB: Claim generation and lease
  W->>T: Read current shipment and validate
  W->>DB: Save baseline and dispatch evidence
  W->>T: POST with persisted key
  T-->>W: Acknowledgement may describe history
  W->>T: GET authoritative state
  W->>DB: Match target and event delta before success
```

```mermaid
sequenceDiagram
  participant W as Operation service
  participant T as TMS
  participant DB as Ledger
  W->>T: POST with fixed body and key
  T--xW: Committed, acknowledgement lost
  W->>T: Read shipment and timeline
  alt Exact effect and one new event
    W->>DB: Verified receipt without retry
  else Completely unchanged snapshot
    W->>DB: Wait with jitter and recheck ownership
    W->>T: Up to two retries for transport or 5xx failure with same body and key
    W->>T: Read again before deciding
  else Conflict or incomplete evidence
    W->>DB: Hold for review or read-only recovery
  end
```

```mermaid
stateDiagram-v2
  [*] --> PENDING
  PENDING --> EXECUTING: lease
  EXECUTING --> SUCCEEDED: evidence
  EXECUTING --> FAILED: definitive rejection
  EXECUTING --> CANCELLED: authority withdrawn before send
  EXECUTING --> UNKNOWN: read unavailable
  EXECUTING --> REVIEW: ambiguous or missing baseline
  UNKNOWN --> EXECUTING: delayed read only
  REVIEW --> EXECUTING: operator verification only
  EXECUTING --> EXECUTING: expired lease, read only
```

The adapter reserves calls per tenant across scans and writes, allowing up to 20 for background intake, 26 for ordinary activity and 30 including urgent calls in 60 seconds. A 429 pauses the tenant. GET uses up to three attempts with jittered backoff on transport errors and server failures. The adapter sends each POST once per explicit dispatch. The ledger permits up to three total sends after transport or server failure with identical evidence, fixed body, fixed key and exponential jitter. A stale acknowledgement or conflict permits another read only. A changed body needs a new proposal and cannot reuse a key. A committed address, payment change or withdrawal may leave the NDR open. Re-ingestion reuses the tenant and NDR identity.

The lease is 100 seconds. The worker checks pending rows older than 90 seconds, expired claims and unknown operations. Missing baseline means review. Delayed reads back off and stop automatic recovery after three generations. No new key on restart. Never use an operator verification to send a second booking. A crash before an outbound call may require manual handling. Shipment evidence lacks an operation identifier, so a concurrent identical external change cannot be attributed with certainty.
