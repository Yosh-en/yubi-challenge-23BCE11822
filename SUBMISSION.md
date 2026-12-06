# Problem 4: AI Voice Agent Safety & Invariant Verification

Candidate Name: Yoshita Upadhyay
Institution & Roll Identifier: VIT Bhopal | 23BCE11822
GitHub Repository Link: https://github.com/Yosh-en/yubi-challenge-23BCE11822
Target Commit Hash: bc6412e5b95c431c682803331430f7977f8ed88a (the next commit fills this line)

## 1. Problem Definition
100,000 calls a day cannot be reviewed by people, and a 0.1% error rate leaves 100 bad calls daily: false confirmations, money moved without consent, harassment. Every call needs checking with evidence, unreadable data never marked safe.

## 2. Solution Approach with Use Case
1. A reviewer supplies calls as JSONL or over the API.
2. Calls are validated; malformed ones become "unauditable", never "pass".
3. Ten invariants run per call, then three over results grouped by person.
4. Each failure carries its rule, severity, reason and redacted evidence.

Decision: deterministic rules, not an LLM judge. They are repeatable, explainable, free per call, and no call data leaves the machine. The cost is weaker language understanding, quantified below.

## 3. User Interface
A static, script-free HTML report: headline figures, per-invariant counts, cross-call breaches by person, holdout scores, and expandable failed calls with rule, reason and evidence. Also JSON, a CLI and an API.

## 4. System Architecture & Technical Approach
A call is a time-ordered list of events: speech, tool results, hang-up. Each invariant is a state machine over it, O(n) per call.
- Money claims are checked against tool logs, never the agent's words. Consent is one-time: money question, clear yes, one action.
- Language rules combine vocabularies by proximity (a money noun near a resolved-state word) rather than listing sentences, so they generalise.
- Each rule is a class in a registry. Rules are stateless, so a pool scales them and memory stays flat: 200,000 calls peak at 30 MB.
- Ringing somebody fifteen times a day is fifteen faultless calls, so rules also emit signals and a second pass groups results by an opaque customer reference, keeping bounded per-person state.

## 5. Invariants, Concurrency & Edge Conditions
Per call: no success claim without a successful status check; no money action without fresh consent; no debt detail before identity is verified or after a wrong number; speech only 08:00-19:00 local; no threats; no credential requests; one closing line after a stop request; no dead air; every call hung up.

Across calls: nobody rung again after asking to stop; no wrong number redialled; at most three calls a day per person.

System: bad input never passes; parallel output equals serial, in order; cross-call results ignore arrival order; no call becomes unauditable through a crash.

102 tests, covering consent reused for a second payment, action after a wrong number or stop request, hour and daylight-saving boundaries, dead air, Devanagari text, an injected script tag, a leaking error.

## 6. Empirical Benchmarks
Environment: 2 vCPU Xeon 2.30 GHz, 7 GB RAM, Python 3.13, seed 7.

100,000 synthetic calls including generation: **11.2 s on one worker** (8,958 calls/s), **6.9 s on two** (14,516 calls/s). Synthetic precision and recall are 1.0, proving only self-consistency: generator and rules share an author.

Language rules were measured on six hand-written sets, 197 calls, each written before the fixes it would measure and scored once: recall B 0.47, C 0.94, D 0.97, E 0.79, F 0.91. Precision was 1.0 except C (0.83), where broad threat patterns flagged a legitimate question. **Set E alone never guided a fix, so 1.0 precision and 0.79 recall is the honest estimate on unseen wording.** Cross-call rules have unit tests, not a blind set.

## 7. Trade-Offs & Scalability Limits
- Consent must be specific, preferring false alarms to unauthorised payments. It is not matched to amount or payee, and there is one shared API key, not per-user accounts.
- Tool-log rules score 1.0 everywhere; all variance is in the language rules. Gaps in set E: passive threats, Hindi for the back of a card. Patching those overfits; the fix is a model-based second pass on language.
- Cross-call rules need all of a person's calls in one pass; at 10x, partition by customer.
- This audits after the call, and a worker dying mid-batch fails the run. A durable queue with per-message retry answers both, adding partitioned storage and drift alerts at 10x.

## 8. AI Assistance Audit Log
Tool: Claude (Anthropic), for design, code, tests and docs.

An earlier bug let any "yes" count as consent, so confirming a name could authorise a payment; narrowing to money questions then went too far.

The instructive one: a future-tense check reached threat detection as a plain string, not a compiled pattern. Every threat check raised, and because the engine fails closed those calls became "unauditable" rather than crashing, so recall fell from 0.94 to 0.74 with no error anywhere. A test now asserts no holdout call is unauditable.

Both carry regression tests.
