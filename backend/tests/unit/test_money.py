"""Tests for the money helpers: rupee text <-> integer paise, and ₹ formatting."""

from decimal import Decimal

import pytest

from app.services.money import (
    MAX_ABS_PAISE,
    InvalidAmountError,
    format_inr,
    paise_to_rupees,
    parse_rupees,
)

# ---------------------------------------------------------------- parse_rupees


@pytest.mark.parametrize(
    ("text", "expected_paise"),
    [
        ("250", 25000),
        ("250.5", 25050),
        ("250.50", 25050),
        ("0.01", 1),
        ("0", 0),
        ("1,234.50", 123450),  # Western grouping
        ("1,23,456", 12345600),  # Indian grouping
        ("₹1,23,456.78", 12345678),  # rupee symbol is allowed
        ("  ₹ 99  ", 9900),  # surrounding spaces are fine
        ("-250", -25000),
        ("+250", 25000),
        ("250.500", 25050),  # trailing zeros are still exact
    ],
)
def test_parse_rupees_from_text(text: str, expected_paise: int) -> None:
    assert parse_rupees(text) == expected_paise


def test_parse_rupees_from_decimal() -> None:
    assert parse_rupees(Decimal("19.99")) == 1999


@pytest.mark.parametrize(
    "bad",
    [
        "",
        "   ",
        "abc",
        "12.345",  # a third decimal place cannot be stored in paise
        "1e3",  # scientific notation is not how people write money
        "NaN",
        "Infinity",
        "12..5",
        "₹",
        "--5",
    ],
)
def test_parse_rupees_rejects_bad_text(bad: str) -> None:
    with pytest.raises(InvalidAmountError):
        parse_rupees(bad)


def test_parse_rupees_rejects_bad_decimal() -> None:
    with pytest.raises(InvalidAmountError):
        parse_rupees(Decimal("0.001"))
    with pytest.raises(InvalidAmountError):
        parse_rupees(Decimal("NaN"))


def test_parse_rupees_rejects_float() -> None:
    # Floats cannot hold 0.1 exactly, so we refuse them outright.
    with pytest.raises(TypeError):
        parse_rupees(0.1)  # type: ignore[arg-type]


def test_parse_rupees_rejects_huge_amounts() -> None:
    too_big = str(MAX_ABS_PAISE // 100 + 1)
    with pytest.raises(InvalidAmountError):
        parse_rupees(too_big)
    with pytest.raises(InvalidAmountError):
        parse_rupees("9" * 40)


# ------------------------------------------------------------ paise_to_rupees


def test_paise_to_rupees_is_exact_decimal() -> None:
    assert paise_to_rupees(25050) == Decimal("250.50")
    assert paise_to_rupees(-1) == Decimal("-0.01")
    assert str(paise_to_rupees(0)) == "0.00"


def test_round_trip() -> None:
    for paise in [0, 1, 99, 100, 12345678, -25000]:
        assert parse_rupees(paise_to_rupees(paise)) == paise


# ------------------------------------------------------------------ format_inr


@pytest.mark.parametrize(
    ("paise", "expected"),
    [
        (0, "₹0.00"),
        (5, "₹0.05"),
        (25000, "₹250.00"),
        (99999, "₹999.99"),
        (100000, "₹1,000.00"),
        (12345678, "₹1,23,456.78"),
        (1234567800, "₹1,23,45,678.00"),
        (100000000000, "₹1,00,00,00,000.00"),
        (-25050, "-₹250.50"),
        (-12345678, "-₹1,23,456.78"),
    ],
)
def test_format_inr_uses_indian_grouping(paise: int, expected: str) -> None:
    assert format_inr(paise) == expected


def test_format_inr_rejects_non_int() -> None:
    with pytest.raises(TypeError):
        format_inr(250.0)  # type: ignore[arg-type]
    with pytest.raises(TypeError):
        format_inr(True)  # bool is technically an int in Python; we refuse it
