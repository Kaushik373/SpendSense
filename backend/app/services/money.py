"""Money helpers: the only place that converts between rupees and paise.

Rules (CLAUDE.md §11):
- Inside the app, money is an `int` number of paise (₹1 = 100 paise). The DB column is BIGINT.
- When we need rupees as a number, we use `Decimal`, never `float`.
- Formatting as "₹1,23,456.78" happens only at the edges (UI, messages).
"""

import re
from decimal import Decimal, InvalidOperation

PAISE_PER_RUPEE = 100

# Guard against typos and overflow: ₹10,000 crore is far above any personal transaction,
# and far below the BIGINT limit (~9.2 * 10^18 paise).
MAX_ABS_PAISE = 10**13

_TWO_PLACES = Decimal("0.01")

# After removing "₹", commas and spaces, an amount must look like: optional sign,
# digits, optionally a dot and more digits. No exponents, no "NaN", no "Infinity".
_AMOUNT_RE = re.compile(r"[+-]?\d+(\.\d+)?")


class InvalidAmountError(ValueError):
    """Raised when text or a Decimal cannot be turned into an exact paise amount."""


def parse_rupees(value: str | Decimal) -> int:
    """Convert a rupee amount ("1,234.50", "₹250", Decimal("19.99")) to integer paise.

    Rejects anything that is not exact to the paisa (e.g. "12.345") instead of rounding,
    because silently rounding money hides bugs.
    """
    if isinstance(value, str):
        cleaned = value.replace("₹", "").replace(",", "").replace(" ", "").strip()
        if not _AMOUNT_RE.fullmatch(cleaned):
            raise InvalidAmountError(f"Not a valid amount: {value!r}")
        amount = Decimal(cleaned)
    elif isinstance(value, Decimal):
        if not value.is_finite():
            raise InvalidAmountError(f"Not a valid amount: {value!r}")
        amount = value
    else:
        # Covers float (inexact) and int (ambiguous: rupees or paise?).
        raise TypeError(f"parse_rupees expects str or Decimal, got {type(value).__name__}")

    # Check size before quantize(): quantize raises on numbers with too many digits.
    if abs(amount) > Decimal(MAX_ABS_PAISE) / PAISE_PER_RUPEE:
        raise InvalidAmountError(f"Amount is too large: {value!r}")

    try:
        rounded = amount.quantize(_TWO_PLACES)
    except InvalidOperation as exc:  # pragma: no cover - guarded by the size check above
        raise InvalidAmountError(f"Not a valid amount: {value!r}") from exc
    if rounded != amount:
        raise InvalidAmountError(f"Amount has more than 2 decimal places: {value!r}")

    return int(rounded * PAISE_PER_RUPEE)


def paise_to_rupees(paise: int) -> Decimal:
    """Convert integer paise to an exact Decimal number of rupees (25050 -> Decimal('250.50'))."""
    _require_int(paise)
    return (Decimal(paise) / PAISE_PER_RUPEE).quantize(_TWO_PLACES)


def format_inr(paise: int) -> str:
    """Format paise for display with Indian digit grouping: 12345678 -> "₹1,23,456.78"."""
    _require_int(paise)
    sign = "-" if paise < 0 else ""
    rupees, remainder = divmod(abs(paise), PAISE_PER_RUPEE)
    return f"{sign}₹{_group_indian(rupees)}.{remainder:02d}"


def _group_indian(number: int) -> str:
    """Indian grouping: last 3 digits together, then groups of 2 (1,23,45,678)."""
    digits = str(number)
    if len(digits) <= 3:
        return digits
    head, tail = digits[:-3], digits[-3:]
    groups: list[str] = []
    while len(head) > 2:
        groups.insert(0, head[-2:])
        head = head[:-2]
    if head:
        groups.insert(0, head)
    return ",".join([*groups, tail])


def _require_int(paise: object) -> None:
    # bool is a subclass of int in Python (True == 1), so exclude it explicitly.
    if not isinstance(paise, int) or isinstance(paise, bool):
        raise TypeError(f"Expected int paise, got {type(paise).__name__}")
