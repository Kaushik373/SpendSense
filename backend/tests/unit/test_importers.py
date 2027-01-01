"""Statement building blocks: masking, amounts, dates, header detection, row extraction,
fingerprints, payment methods and the file parsers. No database, no network."""

import datetime as dt
from decimal import Decimal

import pytest

from app.domain.entities import ColumnMapping
from app.domain.enums import AccountType, AmountMode, PaymentMethod
from app.domain.errors import InvalidInputError
from app.importers.base import PasswordRequiredError, UnreadableFileError
from app.importers.csv_xlsx import CsvParser, XlsxParser
from app.importers.dedupe import FingerprintCounter
from app.importers.factory import DefaultParserFactory
from app.importers.layout import find_header_row, header_signature, suggest_mapping
from app.importers.masking import mask_text
from app.importers.normalise import (
    _RowError,
    detect_date_format,
    detect_payment_method,
    extract_rows,
    parse_amount,
    parse_date,
)
from app.importers.pdf import PdfParser
from tests.fixtures.statements import APRIL, HEADER, csv_bytes, pdf_bytes, statement, xlsx_bytes

HDFC_MAPPING = ColumnMapping(
    date=0, description=(1,), amount_mode=AmountMode.DEBIT_CREDIT, debit=4, credit=5, reference=2
)

# ------------------------------------------------------------------------------ masking


@pytest.mark.parametrize(
    ("raw", "masked"),
    [
        ("Account No : 50100123456789", "Account No : XXXX6789"),
        ("UPI-SWIGGY-412345678901", "UPI-SWIGGY-XXXX8901"),
        ("paid 9876543210@ybl", "paid XXXX3210@ybl"),
        ("card 4111 1111 1111 1234 used", "card XXXX1234 used"),
        ("POS 416021XXXXXX9876 CHAI", "POS 416021XXXXXX9876 CHAI"),  # already only 4 shown
        ("ref XXXXXX123456", "ref XXXX3456"),
        ("CHAI POINT 60", "CHAI POINT 60"),  # short numbers untouched
        ("NEFT0001", "NEFT0001"),
    ],
)
def test_mask_text_keeps_only_last_four_digits(raw: str, masked: str) -> None:
    assert mask_text(raw) == masked


# ------------------------------------------------------------------------------ amounts


@pytest.mark.parametrize(
    ("cell", "paise", "tag"),
    [
        ("1,234.50", 123450, None),
        ("1,23,456.78", 12345678, None),  # Indian grouping
        ("450.00 Dr", 45000, -1),
        ("450.00 CR", 45000, 1),
        ("Dr 99", 9900, -1),
        ("(500.00)", -50000, None),
        ("-75.5", -7550, None),
        ("₹ 99", 9900, None),
        ("INR 1,000", 100000, None),
        (Decimal("1234.5"), 123450, None),
    ],
)
def test_parse_amount_reads_exactly(cell: object, paise: int, tag: int | None) -> None:
    amount = parse_amount(cell)  # type: ignore[arg-type]
    assert amount is not None
    assert (amount.paise, amount.tag) == (paise, tag)


@pytest.mark.parametrize("cell", [None, "", "-", "--", "0.00", "NIL", Decimal(0)])
def test_parse_amount_empty_means_none(cell: object) -> None:
    assert parse_amount(cell) is None  # type: ignore[arg-type]


@pytest.mark.parametrize("cell", ["abc", "1.234", "1e5", dt.date(2026, 4, 1)])
def test_parse_amount_refuses_unreadable(cell: object) -> None:
    with pytest.raises(_RowError):
        parse_amount(cell)  # type: ignore[arg-type]


# -------------------------------------------------------------------------------- dates


@pytest.mark.parametrize(
    ("values", "fmt"),
    [
        (["01/04/2026", "15/04/2026"], "%d/%m/%Y"),
        (["01/04/26", "15/04/26"], "%d/%m/%y"),
        (["01-Apr-2026", "15-Apr-2026"], "%d-%b-%Y"),
        (["01 Apr 2026", "15 APR 2026"], "%d %b %Y"),
        (["2026-04-01"], "%Y-%m-%d"),
        (["01/04/2026 10:22:05", "15/04/2026 18:01"], "%d/%m/%Y"),  # times ignored
    ],
)
def test_detect_date_format(values: list[str], fmt: str) -> None:
    assert detect_date_format(values) == fmt  # type: ignore[arg-type]


def test_day_comes_first_never_month() -> None:
    # 03/04/2026 is 3 April in India, not 4 March.
    assert parse_date("03/04/2026", detect_date_format(["03/04/2026"])) == dt.date(2026, 4, 3)


def test_native_excel_dates_need_no_format() -> None:
    assert detect_date_format([dt.date(2026, 4, 1)]) is None
    assert parse_date(dt.date(2026, 4, 1), None) == dt.date(2026, 4, 1)


# ------------------------------------------------------------------------------- layout


def test_header_found_below_the_preamble() -> None:
    assert find_header_row(statement(APRIL)) == 4  # type: ignore[arg-type]


def test_no_header_is_a_clear_error() -> None:
    with pytest.raises(UnreadableFileError, match="column headings"):
        find_header_row([["just", "some"], ["text", "here"]])


def test_suggest_mapping_debit_credit_layout() -> None:
    assert suggest_mapping(HEADER) == HDFC_MAPPING


def test_suggest_mapping_prefers_transaction_date_over_value_date() -> None:
    headers = ["Value Date", "Txn Date", "Description", "Ref No./Cheque No.", "Debit", "Credit"]
    mapping = suggest_mapping(headers)
    assert mapping is not None
    assert (mapping.date, mapping.reference, mapping.debit, mapping.credit) == (1, 3, 4, 5)


def test_suggest_mapping_amount_with_dr_cr_column() -> None:
    mapping = suggest_mapping(["Tran Date", "Particulars", "Amount", "Dr/Cr", "Balance"])
    assert mapping == ColumnMapping(
        date=0, description=(1,), amount_mode=AmountMode.AMOUNT_AND_TYPE, amount=2, type_column=3
    )


def test_suggest_mapping_signed_amount() -> None:
    mapping = suggest_mapping(["Date", "Remarks", "Amount (INR)"])
    assert mapping is not None and mapping.amount_mode is AmountMode.SIGNED


def test_signature_ignores_case_and_punctuation_but_not_order() -> None:
    assert header_signature(["Date", "Narration"]) == header_signature(["DATE ", "narration."])
    assert header_signature(["Date", "Narration"]) != header_signature(["Narration", "Date"])


# ----------------------------------------------------------------------- row extraction


def _extract(rows: list[list[object]], mapping: ColumnMapping = HDFC_MAPPING):  # noqa: ANN202
    grid = [HEADER, *rows]
    return extract_rows(grid, 0, mapping, len(HEADER))  # type: ignore[arg-type]


def test_extract_signs_and_paise() -> None:
    result = _extract(APRIL)
    assert result.problems == []
    assert result.date_format == "%d/%m/%y"
    assert [r.amount_paise for r in result.rows] == [
        -45000,
        8500000,
        -200000,
        -123456,
        -6000,
        -6000,
    ]
    assert result.rows[0].date == dt.date(2026, 4, 1)
    assert result.rows[0].reference == "0000412345678901"
    assert result.rows[0].line == 2


def test_extract_joins_wrapped_narration_and_skips_noise() -> None:
    result = _extract(
        [
            ["", "OPENING BALANCE", "", "", "", "", "50,000.00"],
            ["01/04/26", "NEFT-RENT FOR APRIL", "R1", "", "15,000.00", "", ""],
            ["", "TO LANDLORD NAME", "", "", "", "", ""],  # wrapped onto a second line
            HEADER,  # header repeated on a new PDF page
            ["Page 2 of 3"],
            ["02/04/26", "OPENING BALANCE B/F", "", "", "", "", "35,000.00"],
        ]
    )
    assert result.problems == []
    assert len(result.rows) == 1
    assert result.rows[0].description_raw == "NEFT-RENT FOR APRIL TO LANDLORD NAME"


def test_extract_reports_unreadable_rows_instead_of_guessing() -> None:
    result = _extract(
        [
            ["31/02/26", "BAD DATE", "", "", "10.00", "", ""],
            ["01/04/26", "BOTH SIDES", "", "", "10.00", "5.00", ""],
            ["01/04/26", "NO AMOUNT", "", "", "", "", ""],
            ["01/04/26", "BAD AMOUNT", "", "", "ten", "", ""],
            ["01/04/26", "GOOD", "", "", "10.00", "", ""],
        ]
    )
    messages = {p.description_raw: p.message for p in result.problems}
    assert messages["BAD DATE"].startswith("Could not read the date")
    assert "Both" in messages["BOTH SIDES"]
    assert messages["NO AMOUNT"] == "No amount in this row"
    assert "amount" in messages["BAD AMOUNT"]
    assert [r.description_raw for r in result.rows] == ["GOOD"]


def test_extract_amount_and_type_mode() -> None:
    mapping = ColumnMapping(
        date=0, description=(1,), amount_mode=AmountMode.AMOUNT_AND_TYPE, amount=2, type_column=3
    )
    grid = [
        ["Date", "Particulars", "Amount", "Dr/Cr"],
        ["01/04/2026", "A", "100.00", "DR"],
        ["01/04/2026", "B", "200.00", "Credit"],
        ["01/04/2026", "C", "300.00", "?"],
    ]
    result = extract_rows(grid, 0, mapping, 4)  # type: ignore[arg-type]
    assert [r.amount_paise for r in result.rows] == [-10000, 20000]
    assert len(result.problems) == 1


def test_extract_signed_mode_card_statement_positive_is_spend() -> None:
    mapping = ColumnMapping(
        date=0, description=(1,), amount_mode=AmountMode.SIGNED, amount=2, negative_is_debit=False
    )
    grid = [
        ["Date", "Details", "Amount"],
        ["01/04/2026", "SHOP", "500.00"],
        ["02/04/2026", "PAYMENT", "-500.00"],
        ["03/04/2026", "REFUND", "50.00 Cr"],
    ]
    result = extract_rows(grid, 0, mapping, 3)  # type: ignore[arg-type]
    assert [r.amount_paise for r in result.rows] == [-50000, 50000, 5000]


def test_mapping_must_point_at_real_columns() -> None:
    bad = ColumnMapping(date=0, description=(1,), amount_mode=AmountMode.SIGNED, amount=9)
    with pytest.raises(InvalidInputError, match="amount column does not exist"):
        _extract([], bad)
    missing = ColumnMapping(date=0, description=(1,), amount_mode=AmountMode.DEBIT_CREDIT, debit=4)
    with pytest.raises(InvalidInputError, match="deposit"):
        _extract([], missing)


# -------------------------------------------------------------------------- fingerprints


def test_fingerprints_are_stable_and_count_identical_rows() -> None:
    def run() -> list[str]:
        counter = FingerprintCounter(account_id=1)
        day = dt.date(2026, 4, 3)
        return [counter.fingerprint(day, -2000, None, "CHAI") for _ in range(2)]

    first, second = run(), run()
    assert first == second  # same file again -> same fingerprints -> nothing added twice
    assert first[0] != first[1]  # two genuine identical payments stay two rows


def test_fingerprint_depends_on_account_and_reference() -> None:
    day = dt.date(2026, 4, 3)
    a = FingerprintCounter(1).fingerprint(day, -100, "REF1", "X")
    assert a != FingerprintCounter(2).fingerprint(day, -100, "REF1", "X")
    assert a != FingerprintCounter(1).fingerprint(day, -100, "REF2", "X")
    # With a reference, a reworded description (CSV vs PDF export) still matches.
    assert a == FingerprintCounter(1).fingerprint(day, -100, "ref1", "X  wrapped")


# ------------------------------------------------------------------------ payment method


@pytest.mark.parametrize(
    ("text", "account", "method"),
    [
        ("UPI-SWIGGY-swiggy@icici", AccountType.BANK, PaymentMethod.UPI),
        ("NEFT-RENT", AccountType.BANK, PaymentMethod.NETBANKING),
        ("IMPS/P2A/123", AccountType.BANK, PaymentMethod.NETBANKING),
        ("POS 4160 CHAI POINT", AccountType.BANK, PaymentMethod.CARD),
        ("AMAZON", AccountType.CARD, PaymentMethod.CARD),
        ("ATW-512345-MG ROAD", AccountType.BANK, PaymentMethod.OTHER),
    ],
)
def test_detect_payment_method(text: str, account: AccountType, method: PaymentMethod) -> None:
    assert detect_payment_method(text, account) is method


# ------------------------------------------------------------------------------ parsers


def test_csv_parser_handles_bom_and_semicolons() -> None:
    grid = CsvParser().read(csv_bytes(statement(APRIL), delimiter=";", bom=True), None)
    assert grid[4] == HEADER
    assert grid[5][4] == "450.00"
    assert grid[5][5] is None  # empty cell


def test_xlsx_parser_gives_decimals_and_dates_never_floats() -> None:
    rows = [HEADER, [dt.datetime(2026, 4, 1), "SHOP", "R1", None, 1234.5, None, 99999.99]]
    grid = XlsxParser().read(xlsx_bytes(rows), None)
    assert grid[1][0] == dt.date(2026, 4, 1)
    assert grid[1][4] == Decimal("1234.5") and isinstance(grid[1][4], Decimal)


def test_pdf_parser_reads_ruled_tables_across_pages() -> None:
    grid = PdfParser().read(pdf_bytes(APRIL, rows_per_page=4), None)
    assert grid[0] == HEADER
    assert grid[1][1] == "UPI-SWIGGY-swiggy@icici-412345678901"
    assert grid.count(HEADER) == 2  # header repeated on page 2; extract_rows skips it
    assert len(grid) == 2 + len(APRIL)


def test_locked_pdf_needs_the_right_password() -> None:
    locked = pdf_bytes(APRIL, password="secret")
    with pytest.raises(PasswordRequiredError, match="password protected") as no_password:
        PdfParser().read(locked, None)
    assert no_password.value.field == "password"
    with pytest.raises(PasswordRequiredError, match="Wrong"):
        PdfParser().read(locked, "guess")
    assert len(PdfParser().read(locked, "secret")) == 1 + len(APRIL)


def test_factory_checks_extension_and_content() -> None:
    factory = DefaultParserFactory()
    assert isinstance(factory.for_file("april.PDF", pdf_bytes([])), PdfParser)
    with pytest.raises(UnreadableFileError, match="CSV, XLSX, XLS or PDF"):
        factory.for_file("statement.docx", b"x")
    with pytest.raises(UnreadableFileError, match="not a real PDF"):
        factory.for_file("statement.pdf", b"Date,Narration\n")
    with pytest.raises(UnreadableFileError, match="not a real XLS"):
        factory.for_file("statement.xls", b"<html><table>")  # banks' fake .xls
    with pytest.raises(UnreadableFileError, match="not a CSV"):
        factory.for_file("statement.csv", pdf_bytes([]))


def test_garbage_pdf_is_refused() -> None:
    with pytest.raises(UnreadableFileError):
        PdfParser().read(b"%PDF-1.4 garbage", None)
