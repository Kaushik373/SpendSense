"""Fake bank statements, built in memory for tests. All data is invented.

- csv_bytes / xlsx_bytes: a grid of cells -> file bytes
- pdf_bytes: a real PDF with a ruled table (what pdfplumber reads), optionally password-locked

HDFC_LIKE mimics the layout of a common Indian bank's export: a preamble with the account
holder and account number, then Date | Narration | Ref | Value date | Withdrawal | Deposit |
Balance, with two-digit years.
"""

import csv
import io

import openpyxl
import pikepdf

Row = list[object]

HEADER = [
    "Date",
    "Narration",
    "Chq./Ref.No.",
    "Value Dt",
    "Withdrawal Amt.",
    "Deposit Amt.",
    "Closing Balance",
]
PREAMBLE: list[Row] = [
    ["FAKE BANK LTD - Statement of account"],
    ["Account No : 50100123456789"],
    ["Mr. A N Other, 12 Example Road, Bengaluru"],
    [],
]
# April 2026. Balances are decoration only.
APRIL: list[Row] = [
    [
        "01/04/26",
        "UPI-SWIGGY-swiggy@icici-412345678901",
        "0000412345678901",
        "01/04/26",
        "450.00",
        "",
        "49,550.00",
    ],
    [
        "01/04/26",
        "SALARY APR 2026 ACME PVT LTD",
        "NEFT0001",
        "01/04/26",
        "",
        "85,000.00",
        "1,34,550.00",
    ],
    [
        "02/04/26",
        "ATW-512345XXXXXX1234-MG ROAD",
        "000000000001",
        "02/04/26",
        "2,000.00",
        "",
        "1,32,550.00",
    ],
    [
        "03/04/26",
        "UPI-SWIGGY INSTAMART-instamart@axis",
        "0000412345678902",
        "03/04/26",
        "1,234.56",
        "",
        "1,31,315.44",
    ],
    [
        "03/04/26",
        "POS 416021XXXXXX9876 CHAI POINT",
        "0000412345678903",
        "03/04/26",
        "60.00",
        "",
        "1,31,255.44",
    ],
    [
        "03/04/26",
        "POS 416021XXXXXX9876 CHAI POINT",
        "0000412345678904",
        "03/04/26",
        "60.00",
        "",
        "1,31,195.44",
    ],
]
# Overlaps April's last day, then adds new rows.
APRIL_TO_MAY: list[Row] = [
    *APRIL[4:],
    [
        "02/05/26",
        "UPI-ZOMATO-zomato@hdfc-512345678901",
        "0000512345678901",
        "02/05/26",
        "320.00",
        "",
        "1,30,875.44",
    ],
    [
        "03/05/26",
        "SALARY MAY 2026 ACME PVT LTD",
        "NEFT0002",
        "03/05/26",
        "",
        "85,000.00",
        "2,15,875.44",
    ],
]


def statement(rows: list[Row], *, preamble: bool = True) -> list[Row]:
    return [*(PREAMBLE if preamble else []), HEADER, *rows]


def csv_bytes(grid: list[Row], *, delimiter: str = ",", bom: bool = False) -> bytes:
    buffer = io.StringIO()
    writer = csv.writer(buffer, delimiter=delimiter)
    for row in grid:
        writer.writerow(["" if c is None else c for c in row])
    text = buffer.getvalue()
    return (("\ufeff" if bom else "") + text).encode("utf-8")


def xlsx_bytes(grid: list[Row]) -> bytes:
    workbook = openpyxl.Workbook()
    sheet = workbook.active
    assert sheet is not None
    for row in grid:
        sheet.append(list(row))
    buffer = io.BytesIO()
    workbook.save(buffer)
    return buffer.getvalue()


_COLUMN_WIDTHS = [48, 170, 78, 48, 62, 62, 66]
_ROW_HEIGHT = 18
_TOP = 800
_LEFT = 30


def pdf_bytes(rows: list[Row], *, password: str | None = None, rows_per_page: int = 30) -> bytes:
    """A statement PDF: a title line, then a ruled table with the header on every page."""
    pdf = pikepdf.new()
    font = pdf.make_indirect(
        pikepdf.Dictionary(
            Type=pikepdf.Name.Font, Subtype=pikepdf.Name.Type1, BaseFont=pikepdf.Name.Helvetica
        )
    )
    chunks = [rows[i : i + rows_per_page] for i in range(0, len(rows), rows_per_page)] or [[]]
    for page_rows in chunks:
        table = [HEADER, *page_rows]
        content = [_text(_LEFT, _TOP + 20, "FAKE BANK LTD  Account No 50100123456789")]
        content.append("0.5 w")
        width = sum(_COLUMN_WIDTHS)
        for i in range(len(table) + 1):  # horizontal rules
            y = _TOP - i * _ROW_HEIGHT
            content.append(f"{_LEFT} {y} m {_LEFT + width} {y} l S")
        x = _LEFT
        bottom = _TOP - len(table) * _ROW_HEIGHT
        for w in [0, *_COLUMN_WIDTHS]:  # vertical rules
            x += w
            content.append(f"{x} {_TOP} m {x} {bottom} l S")
        for i, row in enumerate(table):
            x = _LEFT
            for w, cell in zip(_COLUMN_WIDTHS, row, strict=False):
                if cell not in (None, ""):
                    content.append(_text(x + 2, _TOP - (i + 1) * _ROW_HEIGHT + 5, str(cell)))
                x += w
        page = pikepdf.Dictionary(
            Type=pikepdf.Name.Page,
            MediaBox=[0, 0, 595, 842],
            Resources=pikepdf.Dictionary(Font=pikepdf.Dictionary(F1=font)),
            Contents=pdf.make_stream("\n".join(content).encode("latin-1")),
        )
        pdf.pages.append(pikepdf.Page(page))
    buffer = io.BytesIO()
    if password:
        pdf.save(buffer, encryption=pikepdf.Encryption(user=password, owner=password + "-owner"))
    else:
        pdf.save(buffer)
    return buffer.getvalue()


def _text(x: float, y: float, text: str) -> str:
    escaped = text.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")
    return f"BT /F1 6 Tf {x} {y} Td ({escaped}) Tj ET"
