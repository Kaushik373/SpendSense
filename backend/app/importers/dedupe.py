"""Duplicate fingerprints for statement rows.

fingerprint = SHA-256 of (account, date, amount, reference-or-description, occurrence)

- reference: the bank's cheque/UTR/ref number when the statement has one, else the raw
  description (normalised: upper case, single spaces).
- occurrence: 1 for the first identical row in a file, 2 for the second, ... Two genuine ₹20
  chai payments on the same day stay two rows, yet re-importing the same file (or an
  overlapping statement) produces the SAME fingerprints, so nothing is added twice.

The database enforces uniqueness of (user_id, dedupe_hash), so even two uploads at once
cannot insert a row twice.
"""

import datetime as dt
import hashlib
from collections import Counter

_VERSION = "v1"  # bump if the recipe ever changes, so old and new fingerprints never collide


def _normalise(text: str) -> str:
    return " ".join(text.upper().split())


class FingerprintCounter:
    """Hands out fingerprints for the rows of ONE file, numbering identical rows."""

    def __init__(self, account_id: int) -> None:
        self._account_id = account_id
        self._seen: Counter[str] = Counter()

    def fingerprint(
        self, date: dt.date, amount_paise: int, reference: str | None, raw_description: str
    ) -> str:
        key_text = _normalise(reference) if reference else _normalise(raw_description)
        base = f"{_VERSION}|{self._account_id}|{date.isoformat()}|{amount_paise}|{key_text}"
        self._seen[base] += 1
        return hashlib.sha256(f"{base}|{self._seen[base]}".encode()).hexdigest()
