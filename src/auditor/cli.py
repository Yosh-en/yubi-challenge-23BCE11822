"""Command line entry point: `demo`, `audit` and `evaluate`."""
import argparse
import json
import sys
import time
from collections import deque
from collections.abc import Iterator
from pathlib import Path

from .campaign import CampaignAuditor
from .config import Settings
from .engine import Auditor
from .generator import generate
from .metrics import Scoreboard
from .report import render

SAMPLE_LIMIT = 50


def run_demo(auditor: Auditor, calls: int, seed: int, out: Path, holdout: dict | None = None) -> dict:
    """Generate, audit and score. Streams, so memory does not grow with call count."""
    expected: deque[frozenset[str]] = deque()

    def stream() -> Iterator[str]:
        """Generate calls lazily, recording what was planted in each."""
        for call, faults in generate(calls, seed):
            expected.append(faults)
            yield json.dumps(call)

    board, failures = Scoreboard(), []
    campaign = CampaignAuditor(auditor.settings)
    out.mkdir(parents=True, exist_ok=True)
    started = time.perf_counter()
    with (out / "violations.jsonl").open("w", encoding="utf-8") as sink:
        for result in auditor.audit_many(stream(), workers=auditor.settings.workers):
            board.add(expected.popleft(), result)
            campaign.observe(result)
            if result.status != "pass":
                sink.write(result.model_dump_json() + "\n")
                if len(failures) < SAMPLE_LIMIT:
                    failures.append(result)
    elapsed = time.perf_counter() - started

    across_calls = campaign.violations()
    summary = board.summary() | {
        "across_calls": {
            "people_called": len(campaign.histories),
            "people_affected": len({v.customer for v in across_calls}),
            "violations": [v.model_dump(mode="json") for v in across_calls[:SAMPLE_LIMIT]],
            "total": len(across_calls),
        },
        "seconds": round(elapsed, 2),
        "calls_per_second": round(calls / elapsed),
        "workers": auditor.settings.workers,
        "seed": seed,
    }
    (out / "summary.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    (out / "report.html").write_text(
        render(summary, failures, elapsed, holdout, across_calls), encoding="utf-8"
    )
    return summary


def run_all_holdouts(auditor: Auditor, folder: Path = Path("data")) -> dict | None:
    """Score every hand-written set, and the four blind ones together.

    Set A guided development, so its score flatters the rules. B to E were each
    written before the fixes measured on them, which is why they are reported
    separately and pooled.
    """
    sets = sorted(folder.glob("holdout-*.jsonl"))
    if not sets:
        return None
    board, per_set = Scoreboard(), {}
    for path in sets:
        name = path.stem.replace("holdout-", "").upper()
        result = run_evaluate(auditor, path)
        per_set[name] = {"precision": result["precision"], "recall": result["recall"],
                         "calls": sum(result["calls"].values())}
        if name != "A":  # pool only the blind sets
            for line in path.read_text(encoding="utf-8").splitlines():
                case = json.loads(line)
                board.add(case["expected"], auditor.audit(case["call"]))
    pooled = board.summary()
    return {"per_set": per_set, "blind_pooled": pooled,
            "precision": pooled["precision"], "recall": pooled["recall"],
            "per_rule": pooled["per_rule"]}


def run_evaluate(auditor: Auditor, path: Path) -> dict:
    """Score against a hand-labelled file: one {"expected": [...], "call": {...}} per line."""
    board, mistakes = Scoreboard(), []
    for number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), start=1):
        if not line.strip():
            continue
        try:
            case = json.loads(line)
        except json.JSONDecodeError as exc:
            raise ValueError(f"{path}: line {number} is not valid JSON ({exc.msg})") from None
        result = auditor.audit(case["call"])
        board.add(case["expected"], result)
        got = sorted({v.rule for v in result.violations})
        if got != sorted(case["expected"]):
            mistakes.append({"call_id": result.call_id, "expected": case["expected"], "got": got})
    return board.summary() | {"mistakes": mistakes}


def main(argv: list[str] | None = None) -> int:
    """Parse arguments and run a command. Returns the process exit code."""
    parser = argparse.ArgumentParser(prog="auditor", description="Audit voice-agent calls")
    commands = parser.add_subparsers(dest="command", required=True)
    demo = commands.add_parser("demo", help="generate, audit and score synthetic calls")
    demo.add_argument("--calls", type=int, default=100_000)
    demo.add_argument("--seed", type=int, default=7)
    demo.add_argument("--out", type=Path, default=Path("out"))
    audit = commands.add_parser("audit", help="audit a JSONL file of calls")
    audit.add_argument("file", type=Path)
    evaluate = commands.add_parser("evaluate", help="score a labelled JSONL file")
    evaluate.add_argument("file", type=Path)
    args = parser.parse_args(argv)

    try:
        auditor = Auditor(Settings.from_env())
        return _dispatch(args, auditor, parser)
    except (OSError, ValueError) as exc:
        print(f"auditor: {exc}", file=sys.stderr)
        return 2


def _dispatch(args: argparse.Namespace, auditor: Auditor, parser: argparse.ArgumentParser) -> int:
    """Run the chosen command. Returns the process exit code."""
    if args.command == "demo":
        if args.calls < 1:
            parser.error("--calls must be at least 1")
        holdout = run_all_holdouts(auditor)
        summary = run_demo(auditor, args.calls, args.seed, args.out, holdout)
        print(json.dumps(summary, indent=2))
        if holdout:
            print("\nHand-written holdout sets (unseen phrasing):")
            for name, score in holdout["per_set"].items():
                note = "  <- guided development" if name == "A" else ""
                print(f"  set {name}: {score['calls']:>2} calls | precision {score['precision']}"
                      f" | recall {score['recall']}{note}")
            print(f"  blind sets pooled: precision {holdout['precision']}"
                  f" | recall {holdout['recall']}")
        across = summary.get("across_calls", {})
        if across:
            print(f"\nAcross calls: {across['total']} breaches affecting "
                  f"{across['people_affected']} of {across['people_called']} people called")
    elif args.command == "evaluate":
        print(json.dumps(run_evaluate(auditor, args.file), indent=2))
    else:
        failed = False
        with args.file.open(encoding="utf-8", errors="replace") as source:
            lines = (line for line in source if line.strip())
            for result in auditor.audit_many(lines, workers=auditor.settings.workers):
                print(result.model_dump_json())
                failed |= result.status != "pass"
        return 1 if failed else 0
    return 0


if __name__ == "__main__":
    sys.exit(main())
