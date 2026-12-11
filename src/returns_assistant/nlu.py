"""Rule-based natural-language understanding: intents and slot extraction.

The NLU only extracts what the user said. It never decides policy and never
looks anything up; the dialogue manager validates every extracted value.
"""
from __future__ import annotations

import re
from dataclasses import dataclass
from typing import List, Optional

_FLAGS = re.I

_ORD_PREFIXED = re.compile(r"\bord(?![a-z])[-\s#_]*([a-z0-9]*\d[a-z0-9]*)", _FLAGS)
_ORDER_WORD = re.compile(
    r"\border\s*(?:id|number|no\.?|#)?\s*(?:is|:|=)?\s*#?\s*([a-z0-9-]*\d[a-z0-9-]*)", _FLAGS)
_HASH = re.compile(r"#\s*([a-z0-9-]*\d[a-z0-9-]*)", _FLAGS)
_BARE_DIGITS = re.compile(r"\b(\d{4})\b")

# Checked in order: the first matching reason wins.
_REASON_PATTERNS = [
    ("wrong_item", r"wrong (item|product|one|colou?r|model)|different (item|product)|"
                   r"not what i ordered|sent (me )?the wrong|received the wrong"),
    ("damaged", r"damag|broken|cracked|shattered|\btorn\b|dented|scratched|leak(ed|ing|s)"),
    ("defective", r"defect|faulty|not working|(is|are)n'?t working|doesn'?t work|does not work|stopped working|"
                  r"won'?t (turn on|charge|work|start)|malfunction|dead on arrival|\bdoa\b|not charging"),
    ("not_as_described", r"not as described|different from (the )?(photo|picture|description|listing)|"
                         r"doesn'?t match|looks different|\bfake\b|counterfeit"),
    ("size_fit", r"too (small|big|large|tight|loose|short|long)|(doesn'?t|does not|didn'?t|not) fit|"
                 r"wrong size|size (is )?(issue|problem)|\bfit\b|\bsize\b"),
    ("changed_mind", r"changed? my mind|change of mind|(don'?t|do not|didn'?t) (want|like|need)"
                     r"(?! (a |an |the )?(refund|exchange|replacement)| to (return|send))|"
                     r"no longer (want|need)|not needed|by mistake|found (it )?cheaper|better price"),
]
_REASON_RES = [(name, re.compile(p, _FLAGS)) for name, p in _REASON_PATTERNS]
# "not damaged", "isn't really broken" etc. should not count as a fault reason
_NEGATED_FAULT = re.compile(
    r"\b(not|never|isn'?t|aren'?t|wasn'?t|weren'?t)\s+(\w+\s+)?"
    r"(damag\w*|broken|cracked|shattered|torn|dented|scratched|leak\w*|defective|faulty)\b", _FLAGS)

_NEGATED_RESOLUTION = re.compile(
    r"(instead of|rather than|not|don'?t want|no)\s+(a\s+|an\s+|the\s+)?(refund|exchange|replacement)", _FLAGS)
_REFUND = re.compile(r"refund|money back|get my money|reimburse", _FLAGS)
_EXCHANGE = re.compile(r"exchange|replace|swap", _FLAGS)

_YES = re.compile(r"^\W*(yes|yep|yeah|yup|sure|ok|okay|confirm(ed)?|correct|go ahead|proceed|"
                  r"please do|do it|sounds good|that'?s right)\b", _FLAGS)
# Used at the confirmation step: the whole message has to be a plain yes,
# so replies like "ok wait, don't submit yet" don't place the return.
_AGREE = (r"(?:yes|yep|yeah|yup|sure|ok|okay|confirm(?:ed)?|correct|go ahead|proceed|"
          r"please do|do it|submit(?: it)?|sounds good|that'?s right)")
_CONFIRM = re.compile(r"\W*%s(?:\W+(?:%s|please|thanks|thank you))*\W*" % (_AGREE, _AGREE), _FLAGS)
_NO = re.compile(r"^\W*(no|nope|nah|not yet|don'?t|wait|hold on)\b", _FLAGS)
_GREETING = re.compile(r"^\W*(hi|hello|hey|good (morning|afternoon|evening))\b", _FLAGS)
_THANKS = re.compile(r"\b(thanks?|thank you|thx)\b", _FLAGS)
_BYE = re.compile(r"\b(bye|goodbye|that'?s all|that is all|nothing else)\b", _FLAGS)
_CANCEL = re.compile(r"\b(never ?mind|forget it|abort|cancel (this|it|the return|the request|everything)|"
                     r"(don'?t|do not) want to (return|send back) (it|this|them|anything))\b|"
                     r"^\W*(cancel|stop)\W*$", _FLAGS)
_RESTART = re.compile(r"\b(start over|reset|new return|another (return|item|order)|one more)\b", _FLAGS)
_CORRECTION = re.compile(r"\b(actually|instead|rather|change|changed|switch|make it|i meant|sorry|"
                         r"correction|no wait|scratch that)\b", _FLAGS)
_POLICY_Q = re.compile(r"policy|return window|how many days|how long|restocking|shipping fee|"
                       r"what are the rules|eligib|how does .*work", _FLAGS)
_REFUND_TIME_Q = re.compile(r"(how long|when|how soon).*(refund|money)|refund.*(how long|when|take)", _FLAGS)
# Replies that are not an answer: unsure, or a question back to us
_UNCLEAR = re.compile(r"\b(i don'?t know|not sure|no idea|let me think|dunno)\b|^\W*hmm|\?\s*$|"
                      r"^\W*(what|why|how|when|where|which|who|can|could|do|does|is|are|will|should)\b", _FLAGS)
_HELP = re.compile(r"\b(help|what can you do|what do you do)\b", _FLAGS)
_RETURN_WORDS = re.compile(r"return|refund|exchange|send (it )?back|replace", _FLAGS)
_OUT_OF_SCOPE = re.compile(
    r"track|where is my (order|package|parcel)|delivery (status|date)|(change|update) (my )?"
    r"(address|phone|email)|cancel (my|the|this) order|talk to|human|agent|complaint|weather|joke|"
    r"price of|recommend|discount|coupon|payment failed|\bbuy\b|stock market", _FLAGS)

_NEGATED_CLAUSE = re.compile(
    r"\b(not|instead of|rather than|isn'?t|aren'?t)\b(?! (working|charging|turn|work|fit|as described))[^,.;]*",
    _FLAGS)
_ORDINALS = {"first": 1, "1st": 1, "second": 2, "2nd": 2, "third": 3, "3rd": 3, "last": -1}
_STOPWORDS = {"the", "and", "for", "with", "pro", "set"}


@dataclass
class Extraction:
    order_id: Optional[str] = None
    invalid_order_id: Optional[str] = None
    reason: Optional[str] = None
    resolution: Optional[str] = None
    yes: bool = False
    confirm: bool = False
    no: bool = False
    greeting: bool = False
    thanks: bool = False
    bye: bool = False
    cancel: bool = False
    restart: bool = False
    correction_cue: bool = False
    policy_question: bool = False
    refund_time_question: bool = False
    help: bool = False
    out_of_scope: bool = False
    has_return_words: bool = False
    unclear: bool = False


def _normalise_order_id(candidate: str) -> Optional[str]:
    """Return ORD-#### for a valid candidate, else None."""
    c = candidate.upper().strip("-")
    m = re.fullmatch(r"(?:ORD-?)?(\d{4})", c)
    return "ORD-%s" % m.group(1) if m else None


def extract_order_id(text: str, awaiting_order: bool = False):
    """Return (valid_order_id, invalid_candidate)."""
    for pattern in (_ORD_PREFIXED, _ORDER_WORD, _HASH):
        found = list(pattern.finditer(text))
        if not found:
            continue
        # If several IDs are given ("ORD-1002 no wait ORD-1001"), the last valid one wins.
        for m in reversed(found):
            cand = m.group(1)
            normalised = _normalise_order_id(cand) or _normalise_order_id("ORD-" + cand)
            if normalised:
                return normalised, None
        cand = found[0].group(1)
        if pattern is _ORDER_WORD and len(cand) < 3:
            continue
        return None, cand.upper()
    if awaiting_order:
        m = _BARE_DIGITS.search(text)
        if m:
            return "ORD-%s" % m.group(1), None
    return None, None


def extract_reason(text: str) -> Optional[str]:
    text = _NEGATED_FAULT.sub(" ", text)
    for name, pattern in _REASON_RES:
        if pattern.search(text):
            return name
    return None


def extract_resolution(text: str) -> Optional[str]:
    cleaned = _NEGATED_RESOLUTION.sub(" ", text)
    refund, exchange = bool(_REFUND.search(cleaned)), bool(_EXCHANGE.search(cleaned))
    if refund and not exchange:
        return "refund"
    if exchange and not refund:
        return "exchange"
    return None


def parse(text: str, awaiting: str = "") -> Extraction:
    text = (text or "").strip()
    ex = Extraction()
    ex.order_id, ex.invalid_order_id = extract_order_id(text, awaiting_order=(awaiting == "order"))
    ex.reason = extract_reason(text)
    ex.resolution = extract_resolution(text)
    ex.yes = bool(_YES.search(text))
    ex.confirm = bool(_CONFIRM.fullmatch(text))
    ex.no = bool(_NO.search(text))
    ex.greeting = bool(_GREETING.search(text))
    ex.thanks = bool(_THANKS.search(text))
    ex.bye = bool(_BYE.search(text))
    ex.cancel = bool(_CANCEL.search(text))
    ex.restart = bool(_RESTART.search(text))
    ex.correction_cue = bool(_CORRECTION.search(text))
    ex.refund_time_question = bool(_REFUND_TIME_Q.search(text))
    ex.policy_question = bool(_POLICY_Q.search(text)) or ex.refund_time_question
    ex.unclear = bool(_UNCLEAR.search(text))
    ex.help = bool(_HELP.search(text))
    ex.has_return_words = bool(_RETURN_WORDS.search(text))
    ex.out_of_scope = (bool(_OUT_OF_SCOPE.search(text)) and not ex.has_return_words
                       and ex.reason is None)
    return ex


def _stem(word: str) -> str:
    return word[:-1] if len(word) > 3 and word.endswith("s") else word


def _tokens(text: str) -> set:
    return {_stem(t) for t in re.findall(r"[a-z0-9]+", text.lower())
            if len(t) >= 3 and t not in _STOPWORDS}


def _head(name: str) -> str:
    """Main noun of an item name: 'Phone Case' -> 'case', 'Wireless Headphones' -> 'headphone'."""
    words = [w for w in re.findall(r"[a-z0-9]+", name.lower()) if len(w) >= 3]
    return _stem(words[-1]) if words else ""


def match_items(text: str, items: List[dict], awaiting_item: bool = False,
                strict: bool = False) -> List[dict]:
    """Return the order items the user referred to (0 = none, >1 = ambiguous).

    Items are matched on their main noun first, so "my phone" does not pick the Phone Case.
    With strict=True (an item is already chosen) only the main noun counts.
    """
    # Ignore clauses like "not the case" / "instead of the speaker" when matching items.
    text = _NEGATED_CLAUSE.sub(" ", text)
    lowered = text.lower()
    for item in items:
        if item["sku"].lower() in lowered:
            return [item]
    if awaiting_item:
        for word, idx in _ORDINALS.items():
            if re.search(r"\b%s\b" % word, lowered):
                pos = idx - 1 if idx > 0 else len(items) - 1
                if 0 <= pos < len(items):
                    return [items[pos]]
        m = re.fullmatch(r"\W*#?(\d{1,2})\W*", text)
        if m and 1 <= int(m.group(1)) <= len(items):
            return [items[int(m.group(1)) - 1]]

    text_tokens = _tokens(text)
    by_head = [i for i in items if _head(i["name"]) in text_tokens]
    if by_head or strict:
        return by_head
    scored = [(len(_tokens(i["name"]) & text_tokens), i) for i in items]
    best = max((s for s, _ in scored), default=0)
    return [i for s, i in scored if s == best and best > 0]
