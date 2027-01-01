"""Hide account numbers, card numbers and phone numbers before anything is stored or shown.

Rule from the brief: mask to the last 4 digits. Applied to descriptions, sample cells and
file names. Duplicate fingerprints are computed from the raw text BEFORE masking (dedupe.py),
so masking never weakens duplicate detection.
"""

import re

# 9+ digits in a row: account numbers (9-18 digits), phone numbers (10), UPI refs (12).
_LONG_NUMBER = re.compile(r"\d{9,}")
# Card numbers written in groups: 4111 1111 1111 1111 / 4111-1111-1111-1111 / 4111 XXXX XXXX 1111
_GROUPED_CARD = re.compile(r"\b[\dX]{4}(?:[ -][\dX]{4}){2,3}\b", re.IGNORECASE)
# Already-masked numbers with a long visible tail, e.g. XXXXXX123456 -> keep only 4.
_PARTLY_MASKED = re.compile(r"[X*]{2,}(\d{5,})", re.IGNORECASE)


def mask_text(text: str) -> str:
    text = _GROUPED_CARD.sub(lambda m: _last4(m.group()), text)
    text = _PARTLY_MASKED.sub(lambda m: _last4(m.group(1)), text)
    return _LONG_NUMBER.sub(lambda m: _last4(m.group()), text)


def _last4(value: str) -> str:
    digits = re.sub(r"\D", "", value)
    return f"XXXX{digits[-4:]}"
