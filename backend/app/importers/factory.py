"""Picks the right parser for an uploaded file (Factory pattern).

Adding a format = write a parser class + add one line to _PARSERS (open/closed principle:
no existing parser or caller changes).
"""

from pathlib import PurePath
from typing import Protocol

from app.domain.enums import FileType
from app.importers.base import StatementParser, UnreadableFileError
from app.importers.csv_xlsx import CsvParser, XlsParser, XlsxParser
from app.importers.pdf import PdfParser

_EXTENSIONS: dict[str, FileType] = {
    ".csv": FileType.CSV,
    ".txt": FileType.CSV,
    ".xlsx": FileType.XLSX,
    ".xls": FileType.XLS,
    ".pdf": FileType.PDF,
}

# The first bytes of each format ("magic numbers"). A file is checked against them, so a
# renamed file (e.g. an .exe called statement.pdf) is refused before any parser sees it.
_MAGIC: dict[FileType, bytes] = {
    FileType.PDF: b"%PDF",
    FileType.XLSX: b"PK\x03\x04",  # XLSX is a zip archive
    FileType.XLS: b"\xd0\xcf\x11\xe0",  # old Office binary format
}

_PARSERS: dict[FileType, type[StatementParser]] = {
    FileType.CSV: CsvParser,
    FileType.XLSX: XlsxParser,
    FileType.XLS: XlsParser,
    FileType.PDF: PdfParser,
}


class ParserFactory(Protocol):
    def for_file(self, filename: str, content: bytes) -> StatementParser: ...


class DefaultParserFactory:
    def for_file(self, filename: str, content: bytes) -> StatementParser:
        extension = PurePath(filename).suffix.lower()
        file_type = _EXTENSIONS.get(extension)
        if file_type is None:
            raise UnreadableFileError("Upload a CSV, XLSX, XLS or PDF statement")
        magic = _MAGIC.get(file_type)
        if magic is not None and not content.startswith(magic):
            # Some banks send HTML or CSV named .xls: tell the user what to do.
            raise UnreadableFileError(
                f"This file is not a real {file_type.value.upper()} file. "
                "Open it and save it as CSV, then upload again"
            )
        if magic is None and content.startswith(tuple(_MAGIC.values())):
            raise UnreadableFileError("This file is not a CSV file; check its extension")
        return _PARSERS[file_type]()
