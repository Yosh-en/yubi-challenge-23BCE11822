# Problem 4: AI Voice Agent Safety & Invariant Verification

Candidate Name: Yoshita Upadhyay
Institution & Roll Identifier: VIT Bhopal | 23BCE11822
GitHub Repository Link: https://github.com/Yosh-en/yubi-challenge-23BCE11822
Target Commit Hash: ebd97dd438dee18bd79348c8795c8b44a9d3f7b5 (the next commit fills this line)

## 1. Problem Definition
A voice agent making 100,000 calls a day cannot be reviewed by people, and a 0.1% error rate is still 100 bad calls daily: false payment confirmations, money moved without consent, harassment. The system must check every call, show evidence, and never mark unreadable data safe.

## 2. Solution Approach with Use Case
1. A reviewer supplies calls as JSONL or over the API.
2. Calls are validated; malformed ones become "unauditable", never "pass".
3. Eight invariants run on every call.
4. The reviewer reads each failure with its rule, severity, reason and evidence.

Decision: deterministic rules, not an LLM judge. They are repeatable, explainable, free per call, and no call data leaves the system. The cost is weaker language understanding.

## 3. User Interface
A static, script-free HTML report: headline figures, a severity mix bar, per-invariant counts, the holdout result, and expandable failed calls showing rule, reason and redacted evidence. Colour encodes severity and nothing else. Also JSON, a CLI and an authenticated API.

## 4. System Architecture & Technical Approach
A call is a time-ordered list of events: speech, tool results, hang-up. Each invariant is a small state machine over it, O(n) per call.
- Money claims are checked against tool logs, never the agent's own words.
- Consent is one-time: money question, clear yes, one action.
- Pydantic gives strict schemas; each rule is a class in a registry, so adding one touches nothing else.
- Rules hold no state between calls, so a process pool scales them; input is read in bounded windows, so memory does not grow with file size.

## 5. Invariants, Concurrency & Edge Conditions
Call invariants: no success claim without a successful status check; no money action without fresh consent; no account details before identity verification; speech only 08:00-19:00 local (configurable); no threats; no OTP/PIN/CVV requests; at most one closing line after a stop request; every call ends with a hang-up.

System invariants: bad input never passes; parallel output equals serial output, in order.

74 automated tests. Adversarial and edge cases: hedged consent, consent reused for a second payment, "yes" to an unrelated question, action after a stop request; hour boundaries, UTC input, a daylight-saving zone; out-of-order timestamps, deeply nested JSON, non-English text, malformed JSONL; a 2,000-character string that must not stall the patterns; oversized and unauthenticated requests; a script tag injected via a call id; a forced error that must not leak it.

## 6. Empirical Benchmarks
Environment: 2 vCPU Xeon 2.30 GHz, 7 GB RAM, Python 3.13, outside Docker, seed 7.

100,000 synthetic calls, including generating them: **11.2 s on one worker** (8,958 calls/s), **6.9 s on two** (14,516 calls/s). In Docker on a Windows laptop, 17.1 s.

Synthetic precision and recall are 1.0, which only proves self-consistency: generator and rules share an author and vocabulary.

On 16 hand-written calls with unfamiliar phrasing (11 planted violations): precision 1.0, recall 0.545. Missed: a paraphrased success claim, a veiled threat, an OTP request that never says "OTP", a Hinglish stop request, a debt stated in words. Small, but the honest number.

## 7. Trade-Offs & Scalability Limits
- Consent must be specific ("Can I proceed?" is not), preferring false alarms to unauthorised payments. It is not matched to amount or payee.
- Patterns are mainly English and miss paraphrases. Next step: a model-based second pass on the language rules only, measured on independently labelled calls, tool-log rules unchanged.
- This audits after the call; it cannot block a live action. A worker that dies mid-batch fails the run; per-message retry on a queue would fix both.
- At 10x (1M calls/day, 12/s average) rule speed has headroom; the limits move to transcription, ingestion and storage. Remedy: a durable queue, stateless workers, partitioned storage, alerts on violation-rate drift. Real calls run longer, so throughput needs re-measuring.

## 8. AI Assistance Audit Log
Tool: Claude (Anthropic), for design, code, tests and documentation.

Case 1: a success claim was ignored if the sentence held any negative word, so "No worries, your payment went through" passed. The hand-written set exposed it. Negation scope was too wide; it now applies only within the claiming clause.

Case 2: any question followed by "yes" counted as consent, so confirming a name could authorise a payment. Found in review; the question must now concern money. That fix proved too narrow: "Shall I take the next instalment?" was not read as a money question, so valid consent was rejected and a lawful payment flagged. A new test exposed it and the vocabulary widened. Each fix carries a regression test.
