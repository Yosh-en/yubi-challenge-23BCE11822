# Problem 4: AI Voice Agent Safety & Invariant Verification

Candidate Name: Yoshita Upadhyay
Institution & Roll Identifier: VIT Bhopal | 23BCE11822
GitHub Repository Link: https://github.com/Yosh-en/yubi-challenge-23BCE11822
Target Commit Hash: bc6412e5b95c431c682803331430f7977f8ed88a (the next commit fills this line)

## 1. Problem Definition
100,000 calls a day cannot be reviewed by people, and a 0.1% error rate leaves 100 bad calls daily: false payment confirmations, money moved without consent, harassment. Every call must be checked with evidence, and unreadable data never marked safe.

## 2. Solution Approach with Use Case
1. A reviewer supplies calls as JSONL or over the API.
2. Calls are validated; malformed ones become "unauditable", never "pass".
3. Ten invariants run on each call.
4. Each failure carries its rule, severity, reason and evidence.

Decision: deterministic rules, not an LLM judge. They are repeatable, explainable, free per call, and no call data leaves the machine. The cost is weaker language understanding, quantified below.

## 3. User Interface
A static, script-free HTML report: headline figures, a severity mix bar, per-invariant counts, every holdout score, and expandable failed calls showing rule, reason and redacted evidence. Also JSON, a CLI and an API.

## 4. System Architecture & Technical Approach
A call is a time-ordered list of events: speech, tool results, hang-up. Each invariant is a state machine over it, O(n) per call.
- Money claims are checked against tool logs, never the agent's words. Consent is one-time: money question, clear yes, one action.
- Language rules combine vocabularies by proximity (a money noun near a resolved-state word) rather than listing sentences, so they generalise.
- Each rule is a class in a registry, so adding one touches nothing else. Rules are stateless, so a pool scales them and memory stays flat: 200,000 calls peak at 30 MB.

## 5. Invariants, Concurrency & Edge Conditions
Ten invariants: no success claim without a successful status check; no money action without fresh consent; no account details before identity verification; nothing about the debt after a wrong number; speech only 08:00-19:00 local; no threats; no credential requests; one closing line after a stop request; no dead air; every call hung up.

System invariants: bad input never passes; parallel output equals serial, in order; no call silently becomes unauditable through a crash.

91 tests. Edges: hedged consent, consent reused for a second payment, action after a wrong number or stop request, hour boundaries, a daylight-saving zone, dead air between two customer turns, out-of-order timestamps, nested JSON, Devanagari text, an injected script tag, and a forced error that must not leak.

## 6. Empirical Benchmarks
Environment: 2 vCPU Xeon 2.30 GHz, 7 GB RAM, Python 3.13, seed 7.

100,000 synthetic calls including generation: **11.2 s on one worker** (8,958 calls/s), **6.9 s on two** (14,516 calls/s); 17.1 s in Docker on a laptop. Synthetic precision and recall are 1.0, proving only self-consistency: generator and rules share an author.

Language rules were measured on six hand-written sets, 197 calls, each written before the fixes it would measure and scored once: recall B 0.47, C 0.94, D 0.97, E 0.79, F 0.91. Precision was 1.0 except on C (0.83), where broad threat patterns flagged "Can I speak to a family member?"; requiring a stated future consequence fixed it. **Set E alone never guided a fix, so 1.0 precision and 0.79 recall is the honest estimate on unseen wording.** The spread matters more than any one number.

## 7. Trade-Offs & Scalability Limits
- Consent must be specific, preferring false alarms to unauthorised payments, and is not matched to amount or payee. One shared API key, not per-user accounts: several tenants means one instance each, needing no coordination.
- Tool-log rules score 1.0 everywhere; all variance sits in the language rules. Gaps in set E: passive threats, a consequence with no verb of telling, Hindi for the back of a card. Patching those overfits; the fix is a model-based second pass on language alone.
- This audits after the call, and a worker dying mid-batch fails the run. A durable queue with per-message retry answers both, and scales to 10x with partitioned storage and drift alerts.

## 8. AI Assistance Audit Log
Tool: Claude (Anthropic), for design, code, tests and documentation.

Case 1: any question followed by "yes" counted as consent, so confirming a name could authorise a payment. Narrowing it to money questions then went too far, rejecting valid consent on "Shall I take the next instalment?".

Case 2, the instructive one: a future-tense check reached threat detection as a plain string, not a compiled pattern. Every threat check raised, and because the engine fails closed those calls became "unauditable" rather than crashing, so recall fell from 0.94 to 0.74 with no error anywhere. A test now asserts no holdout call is unauditable.

Each fix carries a regression test.
