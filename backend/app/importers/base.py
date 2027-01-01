"""What every statement parser shares: the cell type, the parser interface and the errors.

Strategy pattern: CSV, XLSX, XLS and PDF parsers are interchangeable strategies behind one
`StatementParser` interface. The import service never knows which one it is using.
"""

import datetime as dt
from decimal import Decimal
from typing import Protocol

from app.domain.enums import FileType
from app.domain.errors import InvalidInputError

# One spreadsheet cell after parsing. Excel numbers arrive as Decimal (never float) and
# Excel dates as date; CSV and PDF give text only.
Cell = str | Decimal | dt.date | None
Grid = list[list[Cell]]

MAX_FILE_BYTES = 10 * 1024 * 1024  # 10 MB: a year of statements is far smaller
MAX_GRID_ROWS = 20_000  # safety cap for hostile or broken files
MAX_PDF_PAGES = 100


class StatementParser(Protocol):
    file_type: FileType

    def read(self, content: bytes, password: str | None) -> Grid:
        """Turn the file into rows of cells. Raises UnreadableFileError or
        PasswordRequiredError. Must never log or keep the content."""
        ...


class UnreadableFileError(InvalidInputError):
    def __init__(self, message: str) -> None:
        super().__init__("file", message)


class PasswordRequiredError(InvalidInputError):
    """The PDF is locked. Field "password" tells the UI to show the password box."""

    def __init__(
        self, message: str = "This PDF is password protected. Enter its password."
    ) -> None:
        super().__init__("password", message)


def cap_rows(grid: Grid) -> Grid:
    if len(grid) > MAX_GRID_ROWS:
        raise UnreadableFileError(f"The file has more than {MAX_GRID_ROWS:,} rows")
    return grid
