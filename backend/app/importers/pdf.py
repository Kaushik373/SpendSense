"""PDF statements: unlock with pikepdf if needed, then read tables with pdfplumber.

The password is used only in memory to decrypt, and is never stored or logged.
"""

import io

import pdfplumber
import pikepdf
from pdfminer.pdfparser import PDFSyntaxError

from app.domain.enums import FileType
from app.importers.base import (
    MAX_PDF_PAGES,
    Grid,
    PasswordRequiredError,
    UnreadableFileError,
    cap_rows,
)

# Fallback for statements drawn without table lines: find columns from text alignment.
_TEXT_TABLES = {"vertical_strategy": "text", "horizontal_strategy": "text"}


class PdfParser:
    file_type = FileType.PDF

    def read(self, content: bytes, password: str | None) -> Grid:
        data = _unlock(content, password)
        grid: Grid = []
        try:
            with pdfplumber.open(io.BytesIO(data)) as pdf:
                if len(pdf.pages) > MAX_PDF_PAGES:
                    raise UnreadableFileError(f"The PDF has more than {MAX_PDF_PAGES} pages")
                for page in pdf.pages:
                    tables = page.extract_tables() or page.extract_tables(_TEXT_TABLES)
                    for table in tables:
                        for row in table:
                            # A narration wrapped over two lines inside one cell -> one line.
                            grid.append([" ".join(c.split()) or None if c else None for c in row])
        except (PDFSyntaxError, ValueError) as exc:
            raise UnreadableFileError("Could not read the PDF") from exc
        if not grid:
            raise UnreadableFileError(
                "No tables found in the PDF (a scanned image cannot be read; download the "
                "statement from net banking instead)"
            )
        return cap_rows(grid)


def _unlock(content: bytes, password: str | None) -> bytes:
    try:
        with pikepdf.open(io.BytesIO(content), password=password or "") as pdf:
            if not pdf.is_encrypted:
                return content
            out = io.BytesIO()
            pdf.save(out)  # saved without encryption, in memory only
            return out.getvalue()
    except pikepdf.PasswordError as exc:
        if password:
            raise PasswordRequiredError("Wrong PDF password. Try again.") from exc
        raise PasswordRequiredError() from exc
    except pikepdf.PdfError as exc:
        raise UnreadableFileError("This is not a readable PDF file") from exc
