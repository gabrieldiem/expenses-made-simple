"""Statement descriptors: the text a bank prints for a purchase, like `COTO CICSA SUC 112`.

Merchant memory matches a descriptor by its key (the descriptor upper-cased with spaces
collapsed), then by its stem: the key without the reference codes a bank appends to every
charge, so `AMZN Mktp US*2K4L87QZ1` and `AMZN Mktp US*7H22K91PL` are the same merchant. A tail
without digits is a name, not a reference: `MERPAGO*LAFAROLA` and `MERPAGO*KDSGN` stay apart.
"""

import re

_SPACES = re.compile(r"\s+")
# A reference: 2+ digits (branch and terminal numbers), or 6+ letters and digits with at
# least one digit, optionally after #.
_REFERENCE = re.compile(r"^#?(?:\d{2,}|(?=[A-Z0-9]*\d)[A-Z0-9]{6,})$")
# Installment markers ("C.03/06", "CUOTA 3/6") mean the same purchase paid in parts.
_INSTALLMENT = re.compile(r"\b(?:C\.?\s?\d{1,2}/\d{1,2}|CUOTA\s+\d{1,2}/\d{1,2})\b")


def descriptor_key(raw: str) -> str:
    """Upper-case, spaces collapsed, trimmed. What merchant memory stores and matches."""
    return _SPACES.sub(" ", raw.strip().upper())


def descriptor_stem(key: str) -> str:
    """The key without trailing reference codes and installment markers."""
    text = _INSTALLMENT.sub("", key).strip()
    head, star, tail = text.rpartition("*")
    if star and _REFERENCE.match(tail.strip()):
        return f"{head}*"
    words = text.split(" ")
    while len(words) > 1 and _REFERENCE.match(words[-1]):
        words.pop()
    return " ".join(words).strip()
