"""Find the header row of a statement, fingerprint it, and suggest a column mapping.

Statements start with a preamble (bank name, your name, address, account number) before the
real table. We look for the row whose cells read like column headings ("Date", "Narration",
"Withdrawal Amt.", ...). Everything above it is ignored and never stored.

This rule-based suggester is a first Strategy; M7 adds an LLM one for layouts it cannot read.
The user always confirms the mapping once per layout, so a wrong guess is never silent.
"""

import hashlib
import re
from dataclasses import dataclass

from app.domain.entities import ColumnMapping
from app.domain.enums import AmountMode
from app.importers.base import Cell, Grid, UnreadableFileError

HEADER_SEARCH_ROWS = 60  # the header is always near the top

_DESCRIPTION = {"narration", "description", "particulars", "remarks", "details"}
_DEBIT = {"withdrawal", "withdrawals", "debit", "debits", "dr"}
_CREDIT = {"deposit", "deposits", "credit", "credits", "cr"}
_AMOUNT = {"amount", "amt"}
_REFERENCE = {"ref", "reference", "chq", "cheque", "utr", "refno"}
_BALANCE = {"balance", "bal"}
_PREFERRED_DATE = {"txn", "transaction", "tran", "posting", "trans"}


def normalise_header(cell: Cell) -> str:
    """ "Withdrawal Amt." -> "withdrawal amt", "Chq./Ref.No." -> "chq ref no"."""
    if cell is None:
        return ""
    return " ".join(re.sub(r"[^a-z0-9]+", " ", str(cell).lower()).split())


def column_roles(header_text: str) -> set[str]:
    """What a heading could mean. Usually one role; empty if unknown."""
    tokens = set(header_text.split())
    roles: set[str] = set()
    if "date" in tokens:
        roles.add("date")
    if tokens & _DESCRIPTION:
        roles.add("description")
    is_type = (
        {"dr", "cr"} <= tokens
        or {"debit", "credit"} <= tokens
        or header_text
        in {
            "type",
            "txn type",
            "transaction type",
        }
    )
    if is_type:
        roles.add("type")
    elif tokens & _DEBIT:
        roles.add("debit")
    elif tokens & _CREDIT:
        roles.add("credit")
    elif tokens & _AMOUNT:
        roles.add("amount")
    if tokens & _REFERENCE:
        roles.add("reference")
    if tokens & _BALANCE:
        roles.discard("amount")
        roles.add("balance")
    return roles


def find_header_row(grid: Grid) -> int:
    """Index of the header row: the early row naming the most known columns, which must
    include a date column and at least one other known column. (The preamble may mention
    a date too, but the real header always names more columns, so it scores higher.)"""
    best_index, best_score = -1, 0
    for index, row in enumerate(grid[:HEADER_SEARCH_ROWS]):
        roles: set[str] = set()
        for cell in row:
            roles |= column_roles(normalise_header(cell))
        score = len(roles)
        if "date" in roles and score >= 2 and score > best_score:
            best_index, best_score = index, score
    if best_index < 0:
        raise UnreadableFileError(
            "Could not find the column headings (Date, Narration/Description, Amount...) "
            "in the first rows of this file"
        )
    return best_index


def header_cells(grid: Grid, header_index: int) -> list[str]:
    """The header row as text, with trailing empty cells dropped."""
    names = [str(c).strip() if c is not None else "" for c in grid[header_index]]
    while names and not names[-1]:
        names.pop()
    return names


def header_signature(headers: list[str]) -> str:
    """Fingerprint of a layout: same headings in the same order = same signature."""
    text = "|".join(normalise_header(h) for h in headers)
    return hashlib.sha256(text.encode()).hexdigest()


@dataclass(frozen=True)
class _Columns:
    date: list[int]
    description: list[int]
    debit: list[int]
    credit: list[int]
    amount: list[int]
    type: list[int]
    reference: list[int]


def suggest_mapping(headers: list[str]) -> ColumnMapping | None:
    """Best guess from the headings, or None if the essentials are missing."""
    found: dict[str, list[int]] = {
        k: [] for k in ("date", "description", "debit", "credit", "amount", "type", "reference")
    }
    for index, name in enumerate(headers):
        for role in column_roles(normalise_header(name)):
            if role in found:
                found[role].append(index)
    cols = _Columns(**found)
    if not cols.date or not cols.description:
        return None

    common = {
        "date": _pick_date_column(headers, cols.date),
        "description": (cols.description[0],),
        "reference": cols.reference[0] if cols.reference else None,
    }
    if cols.debit and cols.credit:
        return ColumnMapping(
            **common,
            amount_mode=AmountMode.DEBIT_CREDIT,
            debit=cols.debit[0],
            credit=cols.credit[0],
        )
    if cols.amount and cols.type:
        return ColumnMapping(
            **common,
            amount_mode=AmountMode.AMOUNT_AND_TYPE,
            amount=cols.amount[0],
            type_column=cols.type[0],
        )
    if cols.amount:
        return ColumnMapping(**common, amount_mode=AmountMode.SIGNED, amount=cols.amount[0])
    return None


def _pick_date_column(headers: list[str], candidates: list[int]) -> int:
    """Prefer the transaction date over the value date."""
    for index in candidates:
        if set(normalise_header(headers[index]).split()) & _PREFERRED_DATE:
            return index
    for index in candidates:
        if "value" not in normalise_header(headers[index]):
            return index
    return candidates[0]
