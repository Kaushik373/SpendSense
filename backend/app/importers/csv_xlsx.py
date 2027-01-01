"""Parsers for CSV, XLSX (modern Excel) and XLS (old Excel) statements.

Why not pandas: pandas guesses column types and turns amounts into floats (money must never be
float), and it is a large install for a low-spec laptop. The standard `csv` module plus
openpyxl/xlrd give us the raw cells, and we convert them exactly ourselves.
"""

import csv
import datetime as dt
import io
from decimal import Decimal

import openpyxl
import xlrd
from openpyxl.utils.exceptions import InvalidFileException

from app.domain.enums import FileType
from app.importers.base import Cell, Grid, UnreadableFileError, cap_rows

_ENCODINGS = ("utf-8-sig", "cp1252")  # utf-8-sig also strips Excel's invisible BOM
_DELIMITERS = ",;\t|"


class CsvParser:
    file_type = FileType.CSV

    def read(self, content: bytes, password: str | None) -> Grid:
        text = _decode(content)
        try:
            rows = list(csv.reader(io.StringIO(text), delimiter=_pick_delimiter(text)))
        except csv.Error as exc:
            raise UnreadableFileError(f"Could not read the CSV file: {exc}") from exc
        return cap_rows([[cell.strip() or None for cell in row] for row in rows])


def _pick_delimiter(text: str) -> str:
    """The delimiter that splits the top of the file into the most columns. (csv.Sniffer gets
    confused by the one-column preamble lines statements start with.)"""
    top = "\n".join(text.splitlines()[:60])

    def widest_row(delimiter: str) -> int:
        try:
            return max(
                (len(r) for r in csv.reader(io.StringIO(top), delimiter=delimiter)), default=0
            )
        except csv.Error:
            return 0

    return max(_DELIMITERS, key=widest_row)  # ties -> the first, i.e. comma


def _decode(content: bytes) -> str:
    for encoding in _ENCODINGS:
        try:
            return content.decode(encoding)
        except UnicodeDecodeError:
            continue
    raise UnreadableFileError("The CSV file is not in a text encoding we can read")


class XlsxParser:
    file_type = FileType.XLSX

    def read(self, content: bytes, password: str | None) -> Grid:
        try:
            # read_only: streams rows instead of loading the whole workbook into memory.
            # data_only: cached formula results, never the formulas themselves.
            workbook = openpyxl.load_workbook(io.BytesIO(content), read_only=True, data_only=True)
        except (InvalidFileException, KeyError, OSError, ValueError) as exc:
            raise UnreadableFileError(
                "Could not open the Excel file (is it password protected? Save it as CSV)"
            ) from exc
        try:
            sheet = workbook.worksheets[0]  # statements have one sheet
            return cap_rows(
                [[_excel_cell(v) for v in row] for row in sheet.iter_rows(values_only=True)]
            )
        finally:
            workbook.close()


class XlsParser:
    file_type = FileType.XLS

    def read(self, content: bytes, password: str | None) -> Grid:
        try:
            book = xlrd.open_workbook(file_contents=content)
        except xlrd.XLRDError as exc:
            raise UnreadableFileError(
                "Could not open the old-style Excel file. Save it as CSV or XLSX and retry"
            ) from exc
        sheet = book.sheet_by_index(0)
        grid: Grid = []
        for r in range(sheet.nrows):
            row: list[Cell] = []
            for c in range(sheet.ncols):
                cell = sheet.cell(r, c)
                if cell.ctype == xlrd.XL_CELL_DATE:
                    row.append(xlrd.xldate_as_datetime(cell.value, book.datemode).date())
                else:
                    row.append(_excel_cell(cell.value))
            grid.append(row)
        return cap_rows(grid)


def _excel_cell(value: object) -> Cell:
    """Convert a spreadsheet value to our Cell type, exactly."""
    if value is None:
        return None
    if isinstance(value, dt.datetime):
        return value.date()
    if isinstance(value, dt.date):
        return value
    if isinstance(value, bool):  # bool is a subclass of int: check it first
        return str(value)
    if isinstance(value, int):
        return Decimal(value)
    if isinstance(value, float):
        # repr() gives the shortest text that round-trips (1234.5, not 1234.4999999...),
        # so Decimal(repr(x)) is exactly the number the cell displays.
        return Decimal(repr(value))
    text = str(value).strip()
    return text or None
