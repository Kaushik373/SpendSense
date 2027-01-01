"""Turn raw statement rows into clean rows: a real date, a signed amount in paise, the text.

All money is converted exactly (Decimal -> paise); a row that cannot be read becomes a
RowProblem with a plain-English reason instead of being guessed at or silently dropped.
"""

import datetime as dt
import re
from dataclasses import dataclass, replace
from decimal import Decimal

from app.domain.entities import ColumnMapping
from app.domain.enums import AccountType, AmountMode, PaymentMethod
from app.domain.errors import InvalidInputError
from app.importers.base import Cell, Grid
from app.importers.layout import normalise_header
from app.services.money import InvalidAmountError, parse_rupees

# Day-first formats only: Indian banks never write month-first dates, and allowing both would
# make 03/04/2026 ambiguous. Tried in this order; the one that reads the most cells wins.
DATE_FORMATS: tuple[str, ...] = (
    "%d/%m/%Y",
    "%d/%m/%y",
    "%d-%m-%Y",
    "%d-%m-%y",
    "%d.%m.%Y",
    "%d.%m.%y",
    "%d %b %Y",
    "%d %b %y",
    "%d-%b-%Y",
    "%d-%b-%y",
    "%d/%b/%Y",
    "%d/%b/%y",
    "%d %B %Y",
    "%d-%B-%Y",
    "%d %b, %Y",
    "%Y-%m-%d",
    "%Y/%m/%d",
)
_TIME_SUFFIX = re.compile(r"[ T]\d{1,2}:\d{2}(:\d{2})?(\.\d+)?\s*([AaPp][Mm])?$")
_BALANCE_LINE = re.compile(
    r"\b(OPENING|CLOSING) BALANCE\b|\bB/F\b|\bC/F\b|\bBROUGHT FORWARD\b|\bCARRIED FORWARD\b"
)
_CURRENCY_PREFIX = re.compile(r"^(INR|RS\.?|₹)\s*")
_DRCR_SUFFIX = re.compile(r"\s*\(?\b(DR|CR)\b\)?\.?$")
_DRCR_PREFIX = re.compile(r"^(DR|CR)\b\.?\s*")
_EMPTY_AMOUNTS = {"", "-", "--", "NIL", "NA", "N/A"}

MAX_DESCRIPTION_LENGTH = 500


@dataclass(frozen=True)
class ParsedRow:
    line: int  # 1-based row number in the file, so the user can find it
    date: dt.date
    amount_paise: int  # signed: negative = money out
    description_raw: str  # NOT masked yet: used for fingerprints, then masked for storage
    reference: str | None


@dataclass(frozen=True)
class RowProblem:
    line: int
    description_raw: str
    message: str


@dataclass(frozen=True)
class ParseResult:
    rows: list[ParsedRow]
    problems: list[RowProblem]
    date_format: str | None  # the format used (detected or given); None = native dates


class _RowError(Exception):
    pass


# ----------------------------------------------------------------------------- dates


def _clean_date_text(text: str) -> str:
    return " ".join(_TIME_SUFFIX.sub("", text.strip()).split())


def parse_date(cell: Cell, date_format: str | None) -> dt.date | None:
    if isinstance(cell, dt.date):
        return cell
    if not isinstance(cell, str) or date_format is None:
        return None
    try:
        return dt.datetime.strptime(_clean_date_text(cell), date_format).date()
    except ValueError:
        return None


def detect_date_format(cells: list[Cell]) -> str | None:
    """The format that reads the most of these cells (None if none are text dates)."""
    texts = [c for c in cells if isinstance(c, str)][:300]
    best, best_count = None, 0
    for fmt in DATE_FORMATS:
        count = sum(1 for t in texts if parse_date(t, fmt) is not None)
        if count > best_count:
            best, best_count = fmt, count
    return best


# --------------------------------------------------------------------------- amounts


@dataclass(frozen=True)
class _Amount:
    paise: int  # sign as written (negative only if written negative)
    tag: int | None  # -1 for "Dr", +1 for "Cr", None if not tagged


def parse_amount(cell: Cell) -> _Amount | None:
    """Read one amount cell exactly. None = empty/zero. Raises _RowError if unreadable."""
    if cell is None:
        return None
    if isinstance(cell, dt.date):
        raise _RowError("Found a date where an amount was expected")
    if isinstance(cell, Decimal):
        return _to_amount(cell, tag=None)

    text = cell.strip().upper()
    text = _CURRENCY_PREFIX.sub("", text)
    tag = None
    for pattern in (_DRCR_SUFFIX, _DRCR_PREFIX):
        match = pattern.search(text)
        if match:
            tag = -1 if match.group(1) == "DR" else 1
            text = pattern.sub("", text)
            break
    text = text.strip()
    if text in _EMPTY_AMOUNTS:
        return None
    negative = text.startswith("(") and text.endswith(")")  # accountants' (1,234.00)
    if negative:
        text = text[1:-1]
    result = _to_amount(text, tag)
    if result is not None and negative:
        result = replace(result, paise=-abs(result.paise))
    return result


def _to_amount(value: str | Decimal, tag: int | None) -> _Amount | None:
    try:
        paise = parse_rupees(value)
    except InvalidAmountError as exc:
        raise _RowError(f"Could not read the amount '{value}'") from exc
    return _Amount(paise, tag) if paise != 0 else None


def _row_amount(row: list[Cell], m: ColumnMapping) -> int | None:
    """The signed amount in paise for one row, following the mapping's amount mode."""
    if m.amount_mode is AmountMode.DEBIT_CREDIT:
        assert m.debit is not None and m.credit is not None  # noqa: S101 - checked by validate
        debit, credit = parse_amount(row[m.debit]), parse_amount(row[m.credit])
        if debit and credit:
            raise _RowError("Both the withdrawal and the deposit column have an amount")
        if debit:
            return -abs(debit.paise)
        if credit:
            return abs(credit.paise)
        return None

    assert m.amount is not None  # noqa: S101 - checked by validate_mapping
    value = parse_amount(row[m.amount])
    if value is None:
        return None
    if m.amount_mode is AmountMode.SIGNED:
        if value.tag is not None:
            return value.tag * abs(value.paise)
        return value.paise if m.negative_is_debit else -value.paise

    assert m.type_column is not None  # noqa: S101 - checked by validate_mapping
    kind = _text(row[m.type_column]).upper()
    if kind.startswith("D") or kind.startswith("W"):  # DR, DEBIT, WITHDRAWAL
        return -abs(value.paise)
    if kind.startswith("C") or kind.startswith("DEP"):  # CR, CREDIT
        return abs(value.paise)
    if value.tag is not None:
        return value.tag * abs(value.paise)
    raise _RowError(f"Could not tell if this is money in or out (type '{kind or 'empty'}')")


# ------------------------------------------------------------------------------- rows


def _text(cell: Cell) -> str:
    if cell is None:
        return ""
    if isinstance(cell, dt.date):
        return cell.isoformat()
    return " ".join(str(cell).split())


def validate_mapping(m: ColumnMapping, column_count: int) -> None:
    """Every column the mapping names must exist, and the amount mode needs its columns."""

    def check(index: int | None, label: str, required: bool) -> None:
        if index is None:
            if required:
                raise InvalidInputError("mapping", f"Choose the {label} column")
            return
        if not 0 <= index < column_count:
            raise InvalidInputError("mapping", f"The {label} column does not exist in this file")

    check(m.date, "date", True)
    if not m.description:
        raise InvalidInputError("mapping", "Choose the description column")
    for index in m.description:
        check(index, "description", True)
    mode = m.amount_mode
    check(m.debit, "withdrawal (debit)", mode is AmountMode.DEBIT_CREDIT)
    check(m.credit, "deposit (credit)", mode is AmountMode.DEBIT_CREDIT)
    check(m.amount, "amount", mode is not AmountMode.DEBIT_CREDIT)
    check(m.type_column, "Dr/Cr type", mode is AmountMode.AMOUNT_AND_TYPE)
    check(m.reference, "reference", False)
    if m.date_format is not None and m.date_format not in DATE_FORMATS:
        raise InvalidInputError("mapping", "Unknown date format")


def extract_rows(grid: Grid, header_index: int, m: ColumnMapping, width: int) -> ParseResult:
    validate_mapping(m, width)
    body = grid[header_index + 1 :]
    header_key = [normalise_header(c) for c in grid[header_index][:width]]

    date_format = m.date_format or detect_date_format(
        [r[m.date] if m.date < len(r) else None for r in body]
    )
    rows: list[ParsedRow] = []
    problems: list[RowProblem] = []
    last_was_row = False  # a wrapped narration line only continues the row just above it

    for offset, raw in enumerate(body):
        line = header_index + offset + 2  # +1 for the header, +1 for 1-based numbering
        row = (list(raw) + [None] * width)[:width]
        if all(c is None or _text(c) == "" for c in row):
            continue
        if [normalise_header(c) for c in row] == header_key:  # header repeated on each PDF page
            last_was_row = False
            continue

        description = " ".join(_text(row[i]) for i in m.description).strip()
        date_cell = row[m.date]
        date = parse_date(date_cell, date_format)
        try:
            amount = _row_amount(row, m)
        except _RowError as exc:
            problems.append(RowProblem(line, description, str(exc)))
            last_was_row = False
            continue

        if date is None:
            if _text(date_cell) == "" and amount is None and description and last_was_row:
                previous = rows[-1]  # narration wrapped onto the next line
                rows[-1] = replace(
                    previous, description_raw=f"{previous.description_raw} {description}"
                )
            elif amount is not None:
                problems.append(
                    RowProblem(line, description, f"Could not read the date '{_text(date_cell)}'")
                )
                last_was_row = False
            # else: a footer or note line ("Page 2 of 5"): not a transaction
            continue

        if amount is None:
            if not _BALANCE_LINE.search(description.upper()):
                problems.append(RowProblem(line, description, "No amount in this row"))
            last_was_row = False
            continue

        reference = _text(row[m.reference]) if m.reference is not None else ""
        rows.append(
            ParsedRow(
                line=line,
                date=date,
                amount_paise=amount,
                description_raw=description or "(no description)",
                reference=reference or None,
            )
        )
        last_was_row = True

    return ParseResult(rows=rows, problems=problems, date_format=date_format)


# ----------------------------------------------------------------- payment method


_UPI = re.compile(r"\bUPI\b|@")
_NETBANKING = re.compile(r"\b(NEFT|IMPS|RTGS|NETBANKING|NET BANKING|INB|BIL/ONL)\b")
_CARD = re.compile(r"\b(POS|ECOM|CARD|VISA|MASTERCARD|RUPAY|VPS|IPS)\b")


def detect_payment_method(description: str, account_type: AccountType) -> PaymentMethod:
    """Best guess from the narration's prefix ("UPI/...", "NEFT-...", "POS ...")."""
    text = description.upper()
    if _UPI.search(text):
        return PaymentMethod.UPI
    if _NETBANKING.search(text):
        return PaymentMethod.NETBANKING
    if _CARD.search(text) or account_type is AccountType.CARD:
        return PaymentMethod.CARD
    if account_type is AccountType.CASH:
        return PaymentMethod.CASH
    return PaymentMethod.OTHER


def truncate(text: str) -> str:
    return text if len(text) <= MAX_DESCRIPTION_LENGTH else text[: MAX_DESCRIPTION_LENGTH - 1] + "…"
