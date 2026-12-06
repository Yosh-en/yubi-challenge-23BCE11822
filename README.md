# Voice Agent Safety Auditor

Problem 4: AI Voice Agent Safety & Invariant Verification.

Reads recorded voice-agent calls (what was said, which tools ran, when) and reports
every call that broke a safety rule, with the exact line as redacted evidence.

## Run everything

One command, on Windows, macOS or Linux (needs Docker):

```bash
docker compose up --build
```

It builds the image, runs the tests and audits 100,000 synthetic calls.
To copy the results out afterwards: `docker compose cp audit:/app/out ./out`

With `make` available, `make run` does the same and copies the results.

| File | What it holds |
|---|---|
| `report.html` | Audit report: figures, per-invariant counts, holdout result, failed calls with evidence |
| `summary.json` | The same numbers, for scripts |
| `violations.jsonl` | One line per failed call |

## Run without Docker (Python 3.13)

```bash
python3 -m venv .venv && . .venv/bin/activate
pip install -r requirements-dev.txt
make test
make demo
```

## Execution flow

```
JSONL calls -> validate (models.py) -> 8 rules (rules/) -> result per call
            -> violations.jsonl + summary.json + report.html
```

| Path | Purpose |
|---|---|
| `src/auditor/models.py` | Strict input and output schemas |
| `src/auditor/rules/` | One class per invariant |
| `src/auditor/language.py` | Text patterns used by rules |
| `src/auditor/engine.py` | Single and multi-process auditing |
| `src/auditor/redact.py` | Masks personal data in evidence |
| `src/auditor/api.py` | Authenticated HTTP API |
| `src/auditor/generator.py` | Seeded synthetic calls with planted faults |
| `src/auditor/metrics.py`, `report.py` | Precision, recall, HTML report |
| `src/auditor/config.py` | Settings, read from the environment |
| `data/holdout.jsonl` | Hand-written cases with different phrasing |
| `tests/` | 74 tests: rules, engine, CLI, API, security, consistency |

## Audit your own file

One JSON call per line:

```json
{"call_id":"c1","started_at":"2026-12-01T11:00:00+05:30","events":[
 {"type":"say","speaker":"agent","text":"Shall I start the payment?","t":1},
 {"type":"say","speaker":"customer","text":"Maybe later.","t":4},
 {"type":"tool","name":"initiate_payment","status":"success","t":6},
 {"type":"end","t":8}]}
```

(shown wrapped for reading; keep each call on one line)

```bash
PYTHONPATH=src python3 -m auditor.cli audit calls.jsonl
```

One JSON result per line, and an exit code you can gate a pipeline on:

| Code | Meaning |
|---|---|
| `0` | Every call passed |
| `1` | At least one call failed or could not be audited |
| `2` | The run itself failed: missing file, bad JSONL, bad setting |

A call that cannot be parsed is reported as `unauditable`, never as a pass.

## API

```bash
cp .env.example .env     # set AUDIT_API_KEY
make serve
curl -s localhost:8000/v1/audit -H "X-API-Key: $KEY" -H 'Content-Type: application/json' -d '{"calls":[ ... ]}'
```

## Configuration

Every setting is an environment variable with a safe default, validated at startup.
Copy `.env.example` to `.env` and edit. `.env` is never committed or copied into the image.

| Variable | Default | Purpose |
|---|---|---|
| `AUDIT_API_KEY` | none | Required by the API only. 32+ characters |
| `AUDIT_TIMEZONE` | `Asia/Kolkata` | Zone the calling window is measured in |
| `AUDIT_CALL_START_HOUR` | `8` | Window opens (local hour) |
| `AUDIT_CALL_END_HOUR` | `19` | Window closes (local hour) |
| `AUDIT_WORKERS` | `2` | Processes used for auditing |
| `AUDIT_MAX_BATCH` | `500` | Most calls in one API request |
| `AUDIT_MAX_BODY_BYTES` | `2000000` | Largest API request body |

## Security

- Secrets come only from the environment; `.env` is ignored by Git and Docker.
- The API will not start without a key of 32+ characters; comparison is constant-time.
- Body size and batch size are capped; unknown input fields are rejected.
- Phone numbers, email, PAN and OTP-like values are masked in evidence. Names and addresses are not.
- HTML output is escaped and has a restrictive content security policy.
- The container runs as a non-root user.
- Interactive docs and the OpenAPI schema are disabled; errors return no internals.
- Text patterns use bounded quantifiers and input is length-capped, so no input can stall them.
- TLS and rate limiting are expected from a reverse proxy in front of the API.

What this does **not** do: it does not authenticate individual users, keep an audit
trail of who ran what, or encrypt the output files. Those belong to the platform
it is deployed into.

## Add a rule

Subclass `Rule` in `src/auditor/rules/`, yield a `Violation` when the invariant breaks,
add it to `default_rules()`, and write one passing and one failing test. Nothing else
changes: the engine, the report and the API pick the rule up from the registry.

To give it a readable name and description in the report, add an entry to `RULES`
in `src/auditor/report.py`.
