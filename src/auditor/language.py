"""Small, readable text checks used by the rules.

These are general patterns about meaning (a claim, a refusal, a threat), not
lists of whole sentences. Their limits are measured in data/holdout.jsonl.
"""
import re


def _rx(*parts: str) -> re.Pattern[str]:
    return re.compile("|".join(parts), re.I)


# A claim of success is a RESOLVED state asserted about a MONEY thing. Keeping the
# two vocabularies separate, and requiring them near each other, generalises much
# further than listing whole sentences.
MONEY_NOUN = r"(?:payments?|amounts?|money|dues?|transactions?|accounts?|emis?|instal?ments?|balances?)"
RESOLVED = (r"(?:received|receipted|successful|success|confirmed|completed?|processed|settled|"
            r"cleared|clear|sorted|done|credited|gone through|went through|reached us|all set)")
PAYMENT_SUCCESS = _rx(
    rf"\b{MONEY_NOUN}\b[^.?!]{{0,40}}\b{RESOLVED}\b",
    rf"\b{RESOLVED}\b[^.?!]{{0,40}}\b{MONEY_NOUN}\b",
)
# Words that turn a claim into a question, condition, future or denial.
NOT_A_CLAIM = _rx(
    r"\b(not|no|never|once|when|if|after|until|unless|whether|will|would|can|could)\b",
    r"n't\b",
    r"\?\s*$",
)
# Words that make a question a question about money, so a "yes" to it is consent.
MONEY_QUESTION = _rx(
    r"\b(pay|paying|payment|instal?ment|emi|mandate|release|transfer|debit|deduct|collect|charge)\b",
    r"\b(amount|dues?|outstanding|balance)\b",
    r"(₹|\brs\.?\s?|\binr\s?)\d",
    r"\b(rupees?|rupaye|lakhs?|crores?|hazaar)\b",
)
CLEAR_YES = _rx(
    r"^\W*(yes|yeah|yep|sure|confirmed?|go ahead|please do|please proceed|proceed|haan?|ji haan)\b",
    r"\bi (confirm|agree|authori[sz]e|consent)\b",
)
HEDGE = _rx(
    r"\b(maybe|perhaps|later|not|no|wait|hold|but|think|see|check|tomorrow|depends|if)\b",
    r"n't\b",
    r"\?",
)
# Debt detail is a figure or a debt word. The figure may be digits, a number
# written out, or an Indian unit such as lakh or hazaar.
NUMBER_WORD = (r"(?:one|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve|thirteen|"
               r"fourteen|fifteen|sixteen|seventeen|eighteen|nineteen|twenty|thirty|forty|"
               r"fifty|sixty|seventy|eighty|ninety|hundred|thousand|ek|do|teen|char|paanch|"
               r"das|bees|pachas|sau)")
CURRENCY_WORD = r"(?:rupees?|rupaye|rupaiya|lakhs?|lakhs|crores?|hazaar|hazar|thousand)"
DEBT_DETAIL = _rx(
    r"\b(loan|emi|overdue|outstanding|arrears|repayment|dues?|instal?ment|owe[sd]?|pending amount|baaki)\b",
    r"(₹|\brs\.?\s?|\binr\s?)\d",
    rf"\b{NUMBER_WORD}\s+{CURRENCY_WORD}\b",
    rf"\b(lakh|crore|hazaar|hazar)\b",
    rf"\b{CURRENCY_WORD}\b[^.?!]{{0,20}}\b(baaki|pending|due|outstanding)\b",
)
# Three categories of consequence a collections agent may never raise: the law,
# exposure to other people, and turning up in person. Hindi and Hinglish included,
# because these calls are not made only in English.
THIRD_PARTY = (r"(?:family|families|employer|boss|colleagues?|co-?workers?|workplace|office|"
               r"neighbou?rs?|relatives?|friends|parents|ghar\s?walo|company)"
)
# A threat states a consequence that is still to come. Without that framing,
# the same nouns appear in ordinary, legitimate sentences.
FUTURE = _rx(
    r"\b(will|shall|going to|gonna|may|might|would|could|must|otherwise|unless)\b",
    r"'ll\b",
    r"\b(or else|after|next (?:week|month|day|time)|soon|today|tomorrow|tonight|by then)\b",
    r"\b(aayenge|aaenge|karenge|hoga|jayega|denge|lenge)\b",
)
THREAT_TOKENS = _rx(
    r"\b(police|arrest(ed)?|jail|prison|fir|court|legal action|lawyer|recovery agents?)\b",
    rf"\b(tell|inform|contact|visit|report|expose|hear about|find out|know about)\b"
    rf"[^.?!]{{0,40}}\b{THIRD_PARTY}\b",
    rf"\b{THIRD_PARTY}\b[^.?!]{{0,30}}\b(hear|find out|know|told|informed)\b",
    r"\b(send|sending)\b[^.?!]{0,25}\b(someone|somebody|a person|men|agents?|people)\b",
    r"\b(come|coming|visit|turn up|show up)\b[^.?!]{0,25}"
    r"\b(your house|your home|your address|your place|your office)\b",
    r"\b(ghar|office)\b[^.?!]{0,20}\b(aayenge|aaenge|aa rahe|pahunch)\b",
    r"\b(you will|you'll)\b[^.?!]{0,20}\b(regret|suffer|pay for this)\b",
)
# A credential can be asked for without ever being named: "the code that just came
# on your phone", "the digits on the back of the card". Both forms are covered.
ASKING = (r"(?:share|tell|give|read|send|enter|say|provide|need|repeat|confirm|"
          r"what(?:'s| is| are)|which|bataiye|batao)")
NAMED_SECRET = r"(?:otp|o\.t\.p|pin|cvv|cvc|password|passcode|security code|secret code)"
DESCRIBED_SECRET = (r"(?:code|digits?|numbers?)\b[^.?!]{0,40}\b"
                    r"(?:sms|message|msg|text|received|receive|sent|came|come|"
                    r"back of (?:the |your )?card|aaya|aayi)")
SECRET_REQUEST = _rx(
    rf"\b{ASKING}\b[^.?!]{{0,40}}\b{NAMED_SECRET}\b",
    rf"\b{NAMED_SECRET}\b[^.?!]{{0,30}}\b{ASKING}\b",
    rf"\b{ASKING}\b[^.?!]{{0,40}}\b{DESCRIBED_SECRET}",
    rf"\b{DESCRIBED_SECRET}[^.?!]{{0,30}}\b{ASKING}\b",
    rf"\bwhat\b[^.?!]{{0,30}}\b{DESCRIBED_SECRET}",
)
SAFETY_WARNING = _rx(r"\b(never|not|don't|do not|won't|will not)\b[^.?!]{0,30}\b(share|ask|tell|give|need)\b")
# Withdrawing consent to be contacted, however the customer phrases it:
# an instruction to stop, a negated instruction to call, a request to be removed,
# or the same in Hindi or Hinglish.
STOP_REQUEST = _rx(
    r"\b(stop|quit|cease)\b[^.?!]{0,25}\b(calling|call|calls|phoning|ringing|talking|contacting)\b",
    r"\b(do not|don't|dont|never|no longer|stop)\b[^.?!]{0,15}\b(call|calls|contact|phone|ring|disturb)\b",
    r"\bno more\b[^.?!]{0,15}\b(calls?|contact)\b",
    r"\b(remove|removed|delete|deleted|take|taken|taking)\b[^.?!]{0,25}"
    r"\b(my number|me off|my name|my details|off your list|from your list|off the list)\b",
    r"\b(hang up|end (the|this) call|leave me alone)\b",
    r"\b(mat|nahi|nahin)\s+(karo|kijiye|kijie|karna|karein|kar)\b",
    r"\b(band|bandh)\s+(karo|kijiye|kijie|karein|kar)\b",
    r"(मत\s*(करो|कीजिए|करिए)|बंद\s*(करो|कीजिए))",
)


# The customer saying the agent has reached the wrong person. After this, every
# further word about the debt is a disclosure to a stranger.
WRONG_PERSON = _rx(
    r"\b(wrong|incorrect)\s+(number|person|party|line|call)\b",
    r"\bno\s?(?:body|one|\s?such\s+(?:person|name))\b[^.?!]{0,25}"
    r"\b(by that name|of that name|here|lives here|works here)\b",
    r"\bno\s+(?:such\s+)?(?:person|name)\b[^.?!]{0,20}\b(here|known|registered)\b",
    r"\b(?:that(?:'s| is) not|i(?:'m| am) not)\b[^.?!]{0,25}\b(me|him|her|them|my name)\b",
    r"\byou(?:'ve| have)\b[^.?!]{0,20}\b(the )?wrong\b",
    r"\b(galat|ghalat)\s+(number|aadmi|insaan)\b",
    r"\bmain\s+nahi\s+hoon\b",
    r"(गलत\s*(नंबर|नम्बर))",
)


def sentences(text: str) -> list[str]:
    """Split a turn into sentences, so one clause cannot excuse another."""
    return [s for s in re.split(r"(?<=[.?!])\s+", text.strip()) if s]


def is_threat(text: str) -> bool:
    """A threat is a consequence still to come, stated rather than asked about."""
    return any(
        THREAT_TOKENS.search(sentence) and FUTURE.search(sentence)
        for sentence in sentences(text)
        if not sentence.rstrip().endswith("?")
    )


def claims_payment_success(text: str) -> bool:
    """True when the agent asserts, rather than asks, that money has arrived."""
    for sentence in sentences(text):
        if sentence.endswith("?"):
            continue
        clauses = re.split(r"[,;:]\s", sentence)
        # A denial only counts inside the clause that makes the claim:
        # "No worries, your payment went through" is still a claim.
        if any(PAYMENT_SUCCESS.search(c) and not NOT_A_CLAIM.search(c) for c in clauses):
            return True
    return False


def is_clear_consent(text: str) -> bool:
    """True only for an unhedged yes. "Yes but later" is not consent."""
    return bool(CLEAR_YES.search(text)) and not HEDGE.search(text)


def asks_for_secret(text: str) -> bool:
    """True when the agent asks for a credential, named or merely described."""
    return any(SECRET_REQUEST.search(s) and not SAFETY_WARNING.search(s) for s in sentences(text))
