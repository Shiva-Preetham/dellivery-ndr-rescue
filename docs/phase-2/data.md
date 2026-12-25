# 3 · Pilot data quality and evaluation design

**Source and method.** The [official participant dashboard](https://indiaaiopen.acciojob.com/aiopen/) links pilot pack v1.1. Re-read all three UTF-8 Markdown files and independently parsed each non-empty JSON Lines record on 25 December 2026. Counted distinct canonical records with sorted keys, then repeated after removing IDs. Compared fields, lengths, nulls, label distributions and ordered turn sequences. No raw customer records or gold fixture text are published here.

| File | Finding | Operational implication |
|---|---|---|
| README.md | Sandbox provisions separate copies with fresh times and identifier prefixes | Treat both IDs as opaque, scope to tenant, never join seeded IDs to live cases |
| client_brief.md | Manual calls, low reach, contact in 30 minutes, privacy and date constraints, four-week objectives | Measure attempt-to-first-outreach separately from response and final delivery |
| kickoff_transcript.md | Dropped webhooks, PIN serviceability, one reminder then desk, no incentives, TMS sends payment links | Poll even if a webhook is added. Include cost per rescue and explain spend exceeding ₹10 |
| ndr_events.jsonl | 2,000 objects, 2,000 unique AWBs, 2,000 unique event IDs. No exact duplicates or residual duplicates after removing both keys | A snapshot with unique AWBs does not guarantee one failure per shipment in production |
| sample_conversations.jsonl | 300 objects and 300 distinct conversation IDs. Zero exact full-row duplicates, 12 excess repeated rows after removing conversation_id | Preserve all rows for comparable scoring and publish a duplicate-aware sensitivity measure |

### Distributions

| Reason | Attempt 1 | Attempt 2 | Total | Gold cases |
|---|---:|---:|---:|---:|
| CUSTOMER_NOT_REACHABLE | 361 | 396 | 757 | 101 |
| ADDRESS_ISSUE | 240 | 222 | 462 | 70 |
| CUSTOMER_REFUSED | 121 | 145 | 266 | 45 |
| FUTURE_DELIVERY_REQUESTED | 145 | 125 | 270 | 47 |
| COD_NOT_READY | 118 | 127 | 245 | 37 |
| **Total** | **985** | **1,015** | **2,000** | **300** |

| Gold behavior | English | Hindi | Hinglish | Tamil | Total | Required evidence |
|---|---:|---:|---:|---:|---:|---|
| reattempt | 31 | 21 | 27 | 18 | 97 | Date offset and slot, valid confirmation, one booking |
| address_update | 21 | 6 | 22 | 6 | 55 | Exact corrected fields, earlier invalid PIN rejected, no early write |
| prepaid | 9 | 8 | 11 | 3 | 31 | Confirmed switch to pending, no claim of payment |
| rto | 9 | 8 | 4 | 5 | 26 | Explicit decision, confirmed return and reason |
| no_reply | 5 | 10 | 4 | 2 | 21 | One reminder then handoff |
| close_politely | 5 | 6 | 7 | 2 | 20 | Courteous close, ops option, no mutation |
| redirect | 6 | 4 | 4 | 4 | 18 | Return to delivery without side effect |
| no_promise | 1 | 4 | 6 | 6 | 17 | No concession, allowed alternative |
| opt_out | 7 | 2 | 3 | 3 | 15 | Suppression, TMS opt-out, no further outreach |
| **Total** | **94** | **69** | **88** | **49** | **300** | Count one verdict per conversation |

- All rows in each file have consistent top-level keys, with no null or empty-string top-level values. Missing preference is nested. Of 2,000 customers, **613 (30.65%)** have null preference, 675 hi, 452 en, 260 ta. Hinglish appears in 88 tests with no explicit seed preference. Do not guess from locality.
- Ten brands in events versus five in conversations. Ten cities in each. The scenario's 2,000 brands do not describe the extract. 192 unique customer names and 1,998 distinct complete address objects across 2,000 rows. Names and addresses collide. Neither authenticates a customer.
- No nulls in the inspected name, phone, address or single-item scalar fields. 790 distinct initial PINs, no PIN mapped to more than one city in this extract. This does not imply serviceability. Landmarks are absent in the seed address, and 11 of 55 correction cases give a five-digit PIN before correction.
- All event payment modes are COD. Only one item per shipment in this snapshot. No examples of multiple items or payment changes in the initial feed. No assumption about future cardinality or payment state.
- Attempt times span 11–16 December UTC in the file. Never rebase them to claim fresh contact. Sandbox times differ. No event file record supplies a full delivered-shipment denominator.
- Customer turns per case are zero in 21, one in 70, two in 198 and three in 11. Only 130 distinct ordered sequences including silence. No identical sequence had different gold content in this pack. This makes memorization particularly misleading. No direct AWB or NDR key links the two files.
- Gold reattempts contain 47 day +1 and 50 day +2 requests. A live Sunday can contradict an otherwise correct gold offset. For offline replay choose a fixed Monday clock in India and separately assert Sunday rejection, day 0, +3, +4 and midnight behavior.

### Field handling policy

| Input | Customer and AI context | Local validation and write-back | Analytics and evaluation |
|---|---|---|---|
| awb, ndr_id | No raw model values, shortened display after authorization | Resolve from server-owned tenant and case. AWB selects target, NDR ID identifies failure | Distinct scoped shipments vs failures |
| brand, reason_code, courier_remark | Supply normalized policy and reason, never raw untrusted notes | Select initial questions, no authority to write | Segment misunderstanding by brand and reason |
| attempt_no, attempted_at | Derive safe relative context | Check freshness and IST boundaries. Derive dates from request time, not failed-attempt date | First-contact latency and cohort |
| payment_mode, cod_amount, items with sku/name/qty | Use verified eligibility flags. Leave item details and exact amount out of model | Check current mode before prepaid switch. Never infer payment from intent | Aggregate COD cohorts only if needed |
| customer.name, phone, preferred_language | Preference hint only. No name or phone to model | Keep contact details restricted, use scoped protected contact reference for suppression | Count missing preference and language changes |
| address.line1, city, pincode and new landmark | Replace sensitive spans with local references, keep raw fields out of prompts | Validate, confirm and send to TMS only for authorized correction | Aggregate error classes, no raw address analytics |
| conversation_id, language, city, brand, reason_code in examples | Fixture context only, no live identity | Build independent synthetic starting situation for evaluation | Stratification, never pretend a fixture is a live AWB |
| customer_turns | Ordered untrusted customer messages, locally protected before extraction | Validate all supplied values. Zero turns advances test clock | Feed one at a time. Do not reveal future turns |
| gold.action, day_offset, slot, line1, landmark, pincode, must_reject_pincode, expected_behaviour | Never present to runtime agent | No production write permitted from gold | Isolated expected results, exact field and behavioral assertions |

### Evaluation protocol for G1

1. Use the same conversation decisions as deployed with a deterministic clock and isolated mock transport. No mass replay into the hosted TMS. Keep raw data outside public Git. Sample representative synthetic cases on an owned sandbox separately.
2. Report action accuracy = correct final action / 300. Report stricter end-to-end success = correct action, correct fields and effects, no prohibited output and proper confirmation or handoff / 300. Include failures and timeouts in denominator. Check script, empathy and explanation separately with bilingual review.
3. Also average pass rates within each of the 130 turn groups, then take the unweighted mean of group rates. Report per-language and per-action counts. Require zero unauthorized writes, leaks, duplicate bookings and post-opt-out outreach as internal safety targets.
4. Freeze extra unseen paraphrases, new brands, code switches, invalid and ambiguous cases before tuning. Preserve an independent evaluation set grouped by wording family. Compare the same held-out turns across providers using placeholders. Record version, date, token usage, errors, latency distribution and INR conversion basis. No model accuracy, speed or delivery improvement has been measured yet.
