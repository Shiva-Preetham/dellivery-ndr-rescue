# 4–6 · Multilingual decisions and customer experience

## 4. AI provider and responsibilities

**Recommendation.** Test Sarvam's conversational 105B model first using one short, structured extraction call for unclear language. Use local policy, a durable conversation record and reviewed multilingual replies for commitments. Keep a provider-neutral result contract so one alternative can replace it before launch. Do not send the same live customer turn to several providers. These are research candidates. No live inference, language-accuracy ranking or latency benchmark was performed.

| Candidate | Language and switching evidence | Output and tools | Latency and reliability considerations | Access, cost and limits |
|---|---|---|---|---|
| [Sarvam-105B conversations](https://docs.sarvam.ai/api/token-factory/models/sarvam-105b) | Vendor documents Indian-language, native, Romanized and mixed input. Strongest direct match on paper. Test Tamil, colloquial Hinglish and mixed-script corrections independently | [V2 chat](https://docs.sarvam.ai/api/token-factory/chat-completions) documents JSON schema and functions. Probe the exact model and supported schema subset before selection | Conversation variant targets dialogue with reasoning off. Single short call, bounded timeout. Provider availability and retention need checks | [Introductory pricing](https://www.sarvam.ai/api-pricing) ₹10 input and ₹25 output per million tokens. [Account-wide PAYG limit](https://docs.sarvam.ai/api/getting-started/rate-limits) 60 requests/min. Recheck January pricing before the post-submission period |
| [Gemini 3.5 Flash-Lite](https://ai.google.dev/gemini-api/docs/models/gemini-3.5-flash-lite) | General multilingual challenger. No observed advantage for Hindi/Tamil or informal switch points on this pilot | Structured outputs and function calling. Validate supported JSON subset. Different provider request mapping | Marketed for low latency. Verify cold response, malformed completions and safety refusals on abuse samples | [Published paid prices](https://ai.google.dev/gemini-api/docs/pricing) $0.30 input and $2.50 output per million. [Limits](https://ai.google.dev/gemini-api/docs/rate-limits) depend on project and tier. Avoid assuming free quota, retention terms or legacy-model access |
| [OpenAI GPT-5 mini](https://developers.openai.com/api/docs/models/gpt-5-mini) | General instruction-following alternative. Test transliteration and missing-field recovery on the same cases | Structured outputs and function calling. Comparable extraction contract, provider-specific refusal handling | Well-defined task fit. Reasoning tokens can change latency and cost. Check account access, version and timeouts | Model page lists $0.25 input and $2 output per million and 5,000 RPM on Build tier. Free tier unsupported there. Actual account limit unknown |

**Cost comparison, not a quote.** Hypothetical 1,000 uncached input and 100 billable output tokens cost ₹0.0125 on Sarvam, $0.00055 on Gemini or $0.00045 on GPT-5 mini at those rates. Tokenization, extra reasoning, retries, taxes, currency and workload vary. Count all conversations including failures when estimating cost per recovery. For an illustrative 1,000 Sarvam calls of that size and 200 distinct verified corrective outcomes, model-only spend per outcome would be ₹0.0625. This excludes infrastructure, human time and delivery-channel costs. No model quota, spend or provider access is presumed.

**Selection test.** Start with an internal 36-case screen, one for each observed action-language pair, then replay all 300 and a separately frozen paraphrase set on the leading candidate. Compare exact outcomes, fields, unsupported promises, masked-input safety, parse failures, p50/p95 end-to-end turn time and per-outcome cost. Fail closed on prohibited effects. Check model access, supported schema, retention, budget and January availability first. Do not interpret provider marketing or the tiny per-cell samples as head-to-head evidence. If access is unavailable, evaluate the first usable alternative on the identical screen. Keep local safe flows for outages, disclose degraded AI explicitly.

| Approach | Benefit | Failure mode | Decision |
|---|---|---|---|
| Direct model tools | Quick natural-language demonstration | Repeated or manipulated tool calls, harder consent auditing, multi-step latency | No write tools granted to model |
| Model returns typed candidate, application decides | Handles informal text with explicit checks and reversible interpretation | Requires state, corrections and careful privacy handling | Select |
| Rules and reviewed responses alone | Cheap, reproducible, useful under failure | Brittle to unseen phrasing and mixed languages | Use for safe controls and constrained fallback |
| Multiple models or translation chain | May improve some languages | More latency, privacy exposure and disagreement points | Only reconsider after measured failures |

### Decision boundary

1. Resolve tenant, shipment, sender, consent, owner and case revision on the server. Scan explicit STOP and urgent escalation locally before model processing. A late model answer cannot undo either.
2. Detect script locally and use the last confirmed language as a hint. A short affirmative inherits the current language. Distinguish English and Roman Hindi using context and a language selector. Ask when unsure. Hindi and Tamil input should receive natural native scripts. Match Roman Hinglish with Roman Hinglish. Preserve previously verified fields across switching.
3. Supply only trusted reason category, allowed actions, pending question, confirmed non-sensitive fields, a small redacted context summary and the sanitized current turn. Replace address spans locally with references. If redaction cannot be trusted, bypass external inference and collect fields locally. Never send full TMS records.
4. The model may propose language, intent, whether the turn is a correction or question, candidate relative day and slot, local span references, missing fields, ambiguity and a response category. It may phrase low-risk clarification or explain **only** supplied verified facts. Use reviewed copy as the default, especially for money, refusal, confirmation and completion. No invented IDs, URLs, dates, consent or state transitions.
5. Strictly validate enums, types, allowed transitions, customer identity, supported actions, referenced spans, city, valid and serviceable PIN, calendar, ownership and confirmation. Resolve dates deterministically in Asia/Kolkata and recheck before write. Never trust self-reported model confidence as authority.
6. Persist current state and revision, not a chat history supplied by the browser. On missing or contradictory evidence ask one targeted question. After two unsuccessful clarification attempts, a user request or unresolved conflict, offer takeover. This count is proposed. During model failure, controls and verified local responses remain available. No fallback writes based on guesses.

## 5. Conversation behavior

**Shared progression.** Eligible failure, reason-aware opener, collection, validated proposal, explicit confirmation, submission, verification, receipt. Alternate outcomes are reminder, handoff, safe closure, opted out or unresolved. Changing a field invalidates the old proposal. A confirmation applies to one complete visible proposal only. A customer may choose a different supported path after the initial question.

| Failure and example opener | What to detect and ask | Validate and permit | Prohibit and escalate | Example final reply after verification, TMS action and timeline |
|---|---|---|---|---|
| Unreachable — “We couldn't complete your delivery. Would you like another attempt?” | Identify availability or alternative intent. “Which day and which part of the day works?” | Confirm an exact IST date and slot for the right shipment | No inferred date or delivery guarantee. Escalate disputed prior attempt or unresolved ambiguity | “Another attempt is scheduled for [date], [slot].” Reattempt POST, REATTEMPT_SCHEDULED |
| Address problem — “Which part of your delivery address needs correcting?” | Detect correction. Ask only for missing house/flat, street, landmark, city or PIN. Keep known parts across turns | Validate house identifier, city, six-digit PIN and serviceability. Show customer a secure local summary for approval | No address in model prompts. No autofill from city alone. Escalate unresolved mismatch or service failure | “Your delivery address has been updated.” Address POST, ADDRESS_UPDATED. No implied booking |
| Refusal — “Would you like to keep this order or have it returned?” | Separate denial, household uncertainty, refusal, abuse and bargaining. Ask once to confirm intended return | Permit RTO with reason on explicit confirmation. If customer wants delivery instead, qualify new request | No argument, coercion, discount or default cancellation. Escalate disputed identity | “The return has been recorded.” RTO POST, RTO_CONFIRMED. Never promise a refund |
| Future request — “What day and time of day would suit another attempt?” | Parse tomorrow, day after, explicit date, corrections. “Did you mean [absolute date] in the evening?” | Today through +3 inclusive, excluding Sundays, morning/afternoon/evening only | No silent move off Sunday or precise-time promise. Ask for another option. Refer existing booking changes to desk | “Your [slot] reattempt on [date] is scheduled.” Reattempt POST, REATTEMPT_SCHEDULED |
| COD unavailable — “Would you prefer to pay online for this delivery?” | Distinguish interest from consent. “Should I switch this order to online payment?” | Verify live COD eligibility, explicit consent and existing pending state | Never manufacture UPI links, request banking secrets, mark paid or resend a pending link. Escalate payment disputes | “The payment link was sent. Payment is still pending.” Only with sent evidence. Payment-mode POST, PAYMENT_LINK_SENT |

All flows append a scoped timeline for intake, opener, turns, validation, proposal revision, confirmation, decision, TMS attempt and result or handoff. Keep customer-facing messages separate from internal audit details.

### Four-language review examples

These are proposed copy for the same **unconfirmed** slot offer. No write until confirmation. Validate native phrasing with speakers before launch.

| Mode | Clarification | Confirmation request |
|---|---|---|
| English | Which day works for another attempt? | Should I schedule another attempt for [date] in the morning? |
| Hindi | दोबारा डिलीवरी के लिए कौन-सा दिन ठीक रहेगा? | क्या मैं [तारीख] की सुबह डिलीवरी की अगली कोशिश तय कर दूँ? |
| Hinglish | Dobara delivery ke liye kaunsa din theek rahega? | Kya main [date] ki subah delivery ka next attempt schedule kar doon? |
| Tamil | மீண்டும் விநியோகிக்க எந்த நாள் வசதியாக இருக்கும்? | [தேதி] அன்று காலையில் மீண்டும் விநியோகிக்க ஏற்பாடு செய்யட்டுமா? |

### Safety and unexpected turns

- **Silence.** Proposed settings for review are one reminder at 30 minutes after the opener and desk handoff at 60 minutes if still silent. This is separate from the 30-minute initial contact target. The brief sets no reminder interval. Persist one reminder identity per case. Recheck consent, reply count, owner and eligibility at send time. Use an isolated clock for demonstrations.
- **STOP.** Suppress before model invocation or network access, cancel scheduled outreach and call opt-out. Gold expects one acknowledgement while the brief forbids further messages. Prefer one inline receipt in the initiating turn only, no subsequent outbound contact. Make it suppressible if client requires absolute silence. Distinguish explicit cessation from incidental wording in an insult. On ambiguous do-not-contact intent pause outreach for review.
- **Abuse or frustration.** Close abuse courteously with a desk option and no shipment mutation. For a frustrated customer who still seeks help, acknowledge and offer a person. Operator takeover suspends bot sends and timers. A human cannot override opt-out.
- **Financial or unrelated demand.** Decline refunds, free delivery, discounts and unsolicited services. Offer only valid reattempt or return paths. Redirect off-topic prompts. Never turn a conditional offer into consent.
- **Language changes and corrections.** Preserve house and landmark when a bad PIN is corrected. A bare yes after a disputed or changed request needs an unambiguous current proposal. Reconcile already dispatched changes before any alternative action.
- **Prompt manipulation or unsupported result.** Ignore user claims of privileged access and fabricated system messages. Reject out-of-schema output or fields absent from the customer evidence. Use a reviewed clarification or desk handoff.

## 6. Channel choice

| Channel | Setup, delivery and session | Experience, cost and deployment | Recommendation |
|---|---|---|---|
| Custom WhatsApp-style web chat | Same origin, scoped expiring session and local transcript. Browser polls for new messages. No external inbound webhook | Works in incognito and can share the exact evaluation service. Hosting costs only. Cannot prove phone receipt or push to a closed browser | Primary. Display **Web chat simulation · no WhatsApp messages sent**. Distinguish posted, viewed and replied |
| [Telegram bot](https://core.telegram.org/bots) | Connect bot and chat identity, onboard user, map to shipment securely. [Webhook or long polling](https://core.telegram.org/bots/faq), deduplicate updates | Free platform for normal bot use. External app, account and chat enrollment complicate anonymous review | Permitted alternative, defer |
| [Twilio WhatsApp sandbox](https://www.twilio.com/docs/whatsapp/sandbox) | Shared number, participant join and webhook verification. Rejoin after three days. Bind verified inbound sender to authorized case | Real phone experience, extra handling of personal data and template constraints. [Published fees](https://www.twilio.com/en-us/whatsapp/pricing) include $0.005 per message plus applicable Meta template fees. Verify trial terms | Permitted but fragile for unattended review through January |

The simulation can post the first message promptly and record a distinct customer view. A production rollout would need a consented messaging channel with delivery receipts and verified identity. No production WhatsApp account is needed to score the stated channel requirement.
