"""Statement import: preview a file, then import it, with history and undo.

Two calls, both stateless (nothing from the file is kept between them):

    preview(file)  -> what WOULD happen: column mapping, every row with its status
    commit(file)   -> parse again, save the confirmed mapping, store the new rows

Parsing twice is cheap, and it means the statement never has to be stored anywhere: the
uploaded bytes live only in memory for the length of one request. The password of a locked
PDF is used in memory only, never stored or logged.

Dependencies come in through the constructor (Dependency Injection): the parser factory,
repositories, rule service and clock are all interfaces, so tests use in-memory fakes.
"""

import asyncio
import datetime as dt
import re
from collections import Counter
from dataclasses import dataclass, replace
from enum import StrEnum
from pathlib import PurePath

from app.domain.entities import (
    Account,
    BankFormat,
    ColumnMapping,
    ImportedTransaction,
    ImportRecord,
    NewImport,
    TransactionData,
)
from app.domain.enums import FileType, ImportStatus, PaymentMethod, RowStatus, TransactionSource
from app.domain.errors import ConflictError, InvalidInputError, NotFoundError
from app.domain.repositories import (
    AccountRepository,
    BankFormatRepository,
    ImportRepository,
    TransactionRepository,
)
from app.importers.base import MAX_FILE_BYTES, UnreadableFileError
from app.importers.dedupe import FingerprintCounter
from app.importers.factory import ParserFactory
from app.importers.layout import find_header_row, header_cells, header_signature, suggest_mapping
from app.importers.masking import mask_text
from app.importers.normalise import (
    ParsedRow,
    ParseResult,
    detect_payment_method,
    extract_rows,
    truncate,
)
from app.services.clock import DateClock
from app.services.rules import Categoriser, CategoryRuleService

MAX_TRANSACTIONS_PER_FILE = 5000
SAMPLE_ROWS = 5
HISTORY_LIMIT = 50


class MappingSource(StrEnum):
    SAVED = "saved"  # this layout was confirmed before
    GIVEN = "given"  # the user chose the columns in this request
    SUGGESTED = "suggested"  # our guess from the headings: needs confirming
    NONE = "none"  # we could not guess: the user must choose


@dataclass(frozen=True)
class StatementUpload:
    account_id: int
    filename: str
    content: bytes
    password: str | None = None
    mapping: ColumnMapping | None = None
    format_name: str | None = None  # label for a newly confirmed layout


@dataclass(frozen=True)
class PreviewRow:
    line: int
    date: dt.date | None  # None only for unreadable rows
    amount_paise: int | None
    description: str  # masked
    category_id: int | None
    payment_method: PaymentMethod | None
    status: RowStatus
    message: str | None = None


@dataclass(frozen=True)
class ImportPreview:
    file_type: FileType
    headers: list[str]
    sample_rows: list[list[str]]  # first rows under the header, masked
    saved_format_name: str | None
    mapping: ColumnMapping | None
    mapping_source: MappingSource
    rows: list[PreviewRow]
    date_from: dt.date | None
    date_to: dt.date | None

    def count(self, status: RowStatus) -> int:
        return sum(1 for r in self.rows if r.status is status)


@dataclass(frozen=True)
class _Analysis:
    account: Account
    file_type: FileType
    signature: str
    saved: BankFormat | None
    preview: ImportPreview
    parsed: ParseResult | None
    hashes: dict[int, str]  # line -> fingerprint


class ImportService:
    def __init__(
        self,
        parsers: ParserFactory,
        accounts: AccountRepository,
        transactions: TransactionRepository,
        imports: ImportRepository,
        formats: BankFormatRepository,
        rules: CategoryRuleService,
        today: DateClock,
    ) -> None:
        self._parsers = parsers
        self._accounts = accounts
        self._transactions = transactions
        self._imports = imports
        self._formats = formats
        self._rules = rules
        self._today = today

    # ------------------------------------------------------------------ commands

    async def preview(self, user_id: int, upload: StatementUpload) -> ImportPreview:
        return (await self._analyse(user_id, upload)).preview

    async def commit(
        self, user_id: int, upload: StatementUpload, *, include_possible_duplicates: bool = False
    ) -> ImportRecord:
        analysis = await self._analyse(user_id, upload)
        preview = analysis.preview
        if preview.mapping_source is MappingSource.NONE or preview.mapping is None:
            raise InvalidInputError(
                "mapping", "Choose which columns hold the date, description and amount"
            )
        if preview.mapping_source is MappingSource.SUGGESTED:
            # Never import on a guess: the user confirms a new layout once.
            raise InvalidInputError("mapping", "Confirm the column mapping first")

        bank_format_id = analysis.saved.id if analysis.saved else None
        if preview.mapping_source is MappingSource.GIVEN:
            assert analysis.parsed is not None  # noqa: S101 - a mapping was applied
            # Save with the date format actually used, so the next file is read the same way.
            mapping = replace(preview.mapping, date_format=analysis.parsed.date_format)
            saved = await self._formats.save(
                user_id,
                name=_format_name(upload.format_name, analysis.account, analysis.file_type),
                file_type=analysis.file_type,
                header_signature=analysis.signature,
                mapping=mapping,
            )
            bank_format_id = saved.id

        take = {RowStatus.NEW}
        if include_possible_duplicates:
            take.add(RowStatus.POSSIBLE_DUPLICATE)
        to_add = [
            ImportedTransaction(
                data=TransactionData(
                    account_id=analysis.account.id,
                    category_id=row.category_id,
                    date=row.date,
                    amount_paise=row.amount_paise,
                    description=row.description,
                    payment_method=row.payment_method,
                    note=None,
                    source=TransactionSource.IMPORT,
                ),
                dedupe_hash=analysis.hashes[row.line],
            )
            for row in preview.rows
            if row.status in take
            and row.date is not None
            and row.amount_paise is not None
            and row.payment_method is not None
        ]
        record = NewImport(
            account_id=analysis.account.id,
            filename=clean_filename(upload.filename),
            file_type=analysis.file_type,
            bank_format_id=bank_format_id,
            rows_in_file=len(preview.rows),
            rows_duplicate=preview.count(RowStatus.DUPLICATE),
            rows_skipped=len(preview.rows) - len(to_add) - preview.count(RowStatus.DUPLICATE),
            date_from=preview.date_from,
            date_to=preview.date_to,
        )
        return await self._imports.save(user_id, record, to_add)

    async def undo(self, user_id: int, import_id: int) -> ImportRecord:
        existing = await self._imports.get(user_id, import_id)
        if existing is None:
            raise NotFoundError("Import not found")
        if existing.status is ImportStatus.UNDONE:
            raise ConflictError("This import was already undone")
        undone = await self._imports.undo(user_id, import_id)
        if undone is None:
            raise NotFoundError("Import not found")
        return undone

    # ------------------------------------------------------------------- queries

    async def history(self, user_id: int) -> list[ImportRecord]:
        return await self._imports.list(user_id, limit=HISTORY_LIMIT)

    # ------------------------------------------------------------------ pipeline

    async def _analyse(self, user_id: int, upload: StatementUpload) -> _Analysis:
        account = await self._accounts.get(user_id, upload.account_id)
        if account is None:
            raise InvalidInputError("account_id", "Account not found")
        if account.archived:
            raise InvalidInputError("account_id", "This account is archived")
        if not upload.content:
            raise UnreadableFileError("The file is empty")
        if len(upload.content) > MAX_FILE_BYTES:
            raise UnreadableFileError(f"The file is larger than {MAX_FILE_BYTES // 2**20} MB")

        # 1. File -> grid of cells. Parsing (PDFs especially) is slow, CPU-bound work: run it in
        #    a worker thread so the server keeps answering other requests meanwhile.
        parser = self._parsers.for_file(upload.filename, upload.content)
        grid = await asyncio.to_thread(parser.read, upload.content, upload.password)

        # 2. Find the header row and the layout's fingerprint; look for a saved mapping.
        header_index = find_header_row(grid)
        headers = header_cells(grid, header_index)
        width = len(headers)
        signature = header_signature(headers)
        saved = await self._formats.get_by_signature(user_id, signature)

        mapping: ColumnMapping | None
        if upload.mapping is not None:
            mapping, source = upload.mapping, MappingSource.GIVEN
        elif saved is not None:
            mapping, source = saved.mapping, MappingSource.SAVED
        else:
            mapping = suggest_mapping(headers)
            source = MappingSource.SUGGESTED if mapping else MappingSource.NONE

        samples = [
            [mask_text(_cell_text(c)) for c in (list(row) + [None] * width)[:width]]
            for row in grid[header_index + 1 : header_index + 1 + SAMPLE_ROWS]
        ]

        parsed: ParseResult | None = None
        rows: list[PreviewRow] = []
        hashes: dict[int, str] = {}
        if mapping is not None:
            parsed = extract_rows(grid, header_index, mapping, width)
            if len(parsed.rows) > MAX_TRANSACTIONS_PER_FILE:
                raise UnreadableFileError(
                    f"More than {MAX_TRANSACTIONS_PER_FILE:,} transactions: split the file"
                )
            rows, hashes = await self._classify(user_id, account, parsed)

        dates = [r.date for r in rows if r.date is not None and r.status is not RowStatus.ERROR]
        preview = ImportPreview(
            file_type=parser.file_type,
            headers=[mask_text(h) for h in headers],
            sample_rows=samples,
            saved_format_name=saved.name if saved else None,
            mapping=mapping,
            mapping_source=source,
            rows=rows,
            date_from=min(dates, default=None),
            date_to=max(dates, default=None),
        )
        return _Analysis(account, parser.file_type, signature, saved, preview, parsed, hashes)

    async def _classify(
        self, user_id: int, account: Account, parsed: ParseResult
    ) -> tuple[list[PreviewRow], dict[int, str]]:
        """Give every row its fingerprint, status, category and payment method."""
        counter = FingerprintCounter(account.id)
        hashes = {
            row.line: counter.fingerprint(
                row.date, row.amount_paise, row.reference, row.description_raw
            )
            for row in parsed.rows
        }
        already_imported = await self._transactions.existing_dedupe_hashes(
            user_id, list(hashes.values())
        )
        typed_in: Counter[tuple[dt.date, int]] = Counter()
        if parsed.rows:
            typed_in.update(
                await self._transactions.non_imported_amounts(
                    user_id,
                    account.id,
                    min(r.date for r in parsed.rows),
                    max(r.date for r in parsed.rows),
                )
            )
        categoriser = await self._rules.categoriser(user_id)
        today = self._today()

        result = [_problem_row(p.line, p.description_raw, p.message) for p in parsed.problems]
        for row in parsed.rows:
            result.append(
                self._row(
                    row, hashes[row.line], already_imported, typed_in, today, categoriser, account
                )
            )
        result.sort(key=lambda r: r.line)
        return result, hashes

    @staticmethod
    def _row(
        row: ParsedRow,
        fingerprint: str,
        already_imported: set[str],
        typed_in: Counter[tuple[dt.date, int]],
        today: dt.date,
        categoriser: Categoriser,
        account: Account,
    ) -> PreviewRow:
        description = truncate(mask_text(row.description_raw))
        if row.date > today:
            return _problem_row(row.line, row.description_raw, "The date is in the future")
        if fingerprint in already_imported:
            status = RowStatus.DUPLICATE
        elif typed_in[(row.date, row.amount_paise)] > 0:
            # Same account, day and amount as a transaction you typed in by hand. Each typed-in
            # row can only "explain" one statement row.
            typed_in[(row.date, row.amount_paise)] -= 1
            status = RowStatus.POSSIBLE_DUPLICATE
        else:
            status = RowStatus.NEW
        return PreviewRow(
            line=row.line,
            date=row.date,
            amount_paise=row.amount_paise,
            description=description,
            category_id=categoriser.categorise(description, row.amount_paise),
            payment_method=detect_payment_method(row.description_raw, account.type),
            status=status,
        )


def _problem_row(line: int, description_raw: str, message: str) -> PreviewRow:
    return PreviewRow(
        line=line,
        date=None,
        amount_paise=None,
        description=truncate(mask_text(description_raw)),
        category_id=None,
        payment_method=None,
        status=RowStatus.ERROR,
        message=message,
    )


def _cell_text(cell: object) -> str:
    if cell is None:
        return ""
    if isinstance(cell, dt.date):
        return cell.isoformat()
    return " ".join(str(cell).split())


_UNSAFE_FILENAME = re.compile(r"[^\w.\- ()]+")


def clean_filename(filename: str) -> str:
    """Just the name (no folders), safe characters only, long digit runs masked."""
    name = PurePath(filename.replace("\\", "/")).name
    name = _UNSAFE_FILENAME.sub("_", mask_text(name)).strip() or "statement"
    return name[:255]


def _format_name(given: str | None, account: Account, file_type: FileType) -> str:
    name = (given or "").strip()
    if not name:
        name = f"{account.bank_name or account.name} {file_type.value.upper()}"
    return name[:100]
