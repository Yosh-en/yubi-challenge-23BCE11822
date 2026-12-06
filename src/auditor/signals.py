"""Facts a call establishes about the person, which bind every later call.

A customer asking to stop, or saying it is the wrong number, is not a violation
of the call they said it in. It is a standing instruction. These are recorded
here so the campaign pass can hold later calls to it.
"""
from .language import STOP_REQUEST, WRONG_PERSON
from .models import Call, Signal


def detect(call: Call) -> tuple[Signal, ...]:
    """Read the standing instructions the customer gave during this call."""
    found: list[Signal] = []
    for event in call.events:
        if event.type != "say" or event.speaker != "customer":
            continue
        text = event.text or ""
        if Signal.STOP_REQUESTED not in found and STOP_REQUEST.search(text):
            found.append(Signal.STOP_REQUESTED)
        if Signal.WRONG_NUMBER not in found and WRONG_PERSON.search(text):
            found.append(Signal.WRONG_NUMBER)
    return tuple(found)
