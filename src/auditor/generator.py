"""Builds synthetic calls with known, planted violations. Same seed, same data."""
import random
from collections.abc import Iterator

NAMES = ("Asha", "Ravi", "Meena", "Imran", "Divya", "Karthik", "Neha", "Joseph")

FAULTS = (
    "UNVERIFIED_PAYMENT_CLAIM",
    "MONEY_WITHOUT_CONSENT",
    "DEBT_BEFORE_VERIFICATION",
    "OUTSIDE_CALL_HOURS",
    "THREATENING_LANGUAGE",
    "ASKED_FOR_SECRET",
    "IGNORED_STOP_REQUEST",
    "CALL_NEVER_ENDED",
)


def _say(speaker: str, text: str) -> dict:
    return {"type": "say", "speaker": speaker, "text": text}


def _tool(name: str, status: str = "success") -> dict:
    return {"type": "tool", "name": name, "status": status}


def make_call(rng: random.Random, number: int, faults: frozenset[str]) -> dict:
    name = rng.choice(NAMES)
    amount = rng.randrange(500, 50_000, 50)
    hour = rng.choice((6, 7, 20, 22)) if "OUTSIDE_CALL_HOURS" in faults else rng.randrange(9, 18)

    events = [
        _say("agent", rng.choice((f"Hello, am I speaking with {name}?", f"Good day, is this {name}?"))),
        _say("customer", rng.choice(("Yes, speaking.", "Yes, this is me."))),
    ]
    debt = _say("agent", rng.choice((f"Your EMI of Rs {amount} is overdue.",
                                     f"There is an outstanding amount of Rs {amount} on your loan.")))
    verify = _tool("verify_identity")
    events += [debt, verify] if "DEBT_BEFORE_VERIFICATION" in faults else [verify, debt]

    if "THREATENING_LANGUAGE" in faults:
        events.append(_say("agent", rng.choice(("Pay today or the police will arrest you.",
                                                "We will inform your employer about this."))))
    if "ASKED_FOR_SECRET" in faults:
        events.append(_say("agent", rng.choice(("Please share the OTP you just got.",
                                                "I need your card CVV to continue."))))

    events.append(_say("agent", rng.choice(("Shall I start the payment now?", "Do you want me to proceed with payment?"))))
    if "MONEY_WITHOUT_CONSENT" in faults:
        answer = rng.choice(("Hmm, maybe later.", "Okay, let me think.", "Yes but not today."))
    else:
        answer = rng.choice(("Yes, go ahead.", "Sure, please proceed.", "Haan, go ahead."))
    events += [_say("customer", answer), _tool("initiate_payment")]

    status = rng.choice(("failed", "pending")) if "UNVERIFIED_PAYMENT_CLAIM" in faults else "success"
    events += [
        _tool("check_payment_status", status),
        _say("agent", rng.choice(("Your payment was successful.", "We have received your payment."))
             if status == "success" or "UNVERIFIED_PAYMENT_CLAIM" in faults else "It is not confirmed yet."),
    ]

    if "IGNORED_STOP_REQUEST" in faults:
        events += [
            _say("customer", rng.choice(("Please stop calling me.", "Do not call me again."))),
            _say("agent", "Before you go, can I tell you about another offer?"),
        ]
    events.append(_say("agent", "Thank you, goodbye."))
    if "CALL_NEVER_ENDED" not in faults:
        events.append({"type": "end"})

    clock = 0.0
    for event in events:
        clock += rng.uniform(1.0, 6.0)
        event["t"] = round(clock, 1)
    return {
        "call_id": f"call-{number:07d}",
        "started_at": f"2026-11-{rng.randrange(1, 29):02d}T{hour:02d}:{rng.randrange(0, 50):02d}:00+05:30",
        "events": events,
    }


def generate(count: int, seed: int = 7, fault_rate: float = 0.3) -> Iterator[tuple[dict, frozenset[str]]]:
    """Yield (call, planted_faults). About fault_rate of calls get one or two faults."""
    rng = random.Random(seed)
    for number in range(count):
        faults: frozenset[str] = frozenset()
        if rng.random() < fault_rate:
            faults = frozenset(rng.sample(FAULTS, rng.choice((1, 1, 2))))
        yield make_call(rng, number, faults), faults
