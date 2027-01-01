"""ImportService end to end over in-memory repositories: preview, confirm mapping, import,
re-import, overlapping statements, typed-in duplicates, undo."""

import dataclasses
import datetime as dt

import pytest

from app.domain.entities import AccountData, ColumnMapping, TransactionData
from app.domain.enums import (
    AccountType,
    AmountMode,
    ImportStatus,
    PaymentMethod,
    RowStatus,
    TransactionSource,
)
from app.domain.errors import ConflictError, InvalidInputError, NotFoundError
from app.importers.base import PasswordRequiredError, UnreadableFileError
from app.importers.factory import DefaultParserFactory
from app.services.imports import ImportService, MappingSource, StatementUpload, clean_filename
from app.services.rules import CategoryRuleService
from tests.fake_repos import (
    InMemoryAccountRepository,
    InMemoryBankFormatRepository,
    InMemoryCategoryRepository,
    InMemoryCategoryRuleRepository,
    InMemoryImportRepository,
    InMemoryTransactionRepository,
)
from tests.fixtures.statements import (
    APRIL,
    APRIL_TO_MAY,
    csv_bytes,
    pdf_bytes,
    statement,
    xlsx_bytes,
)

USER = 1
TODAY = dt.date(2026, 12, 30)
MAPPING = ColumnMapping(
    date=0, description=(1,), amount_mode=AmountMode.DEBIT_CREDIT, debit=4, credit=5, reference=2
)


@dataclasses.dataclass
class World:
    service: ImportService
    transactions: InMemoryTransactionRepository
    formats: InMemoryBankFormatRepository
    account_id: int


@pytest.fixture
async def world() -> World:
    accounts = InMemoryAccountRepository()
    account = await accounts.add(USER, AccountData("HDFC Savings", AccountType.BANK, "HDFC"))
    transactions = InMemoryTransactionRepository()
    formats = InMemoryBankFormatRepository()
    rules = CategoryRuleService(InMemoryCategoryRuleRepository(), InMemoryCategoryRepository())
    service = ImportService(
        DefaultParserFactory(),
        accounts,
        transactions,
        InMemoryImportRepository(transactions),
        formats,
        rules,
        lambda: TODAY,
    )
    return World(service, transactions, formats, account.id)


def upload(world: World, content: bytes, name: str = "april.csv", **kw: object) -> StatementUpload:
    return StatementUpload(account_id=world.account_id, filename=name, content=content, **kw)  # type: ignore[arg-type]


APRIL_CSV = csv_bytes(statement(APRIL))


async def test_first_preview_suggests_a_mapping_and_classifies_rows(world: World) -> None:
    preview = await world.service.preview(USER, upload(world, APRIL_CSV))
    assert preview.mapping_source is MappingSource.SUGGESTED
    assert preview.mapping == MAPPING
    assert preview.count(RowStatus.NEW) == 6
    assert (preview.date_from, preview.date_to) == (dt.date(2026, 4, 1), dt.date(2026, 4, 3))
    swiggy, salary, atm, instamart, chai, _ = preview.rows
    assert (swiggy.amount_paise, swiggy.category_id, swiggy.payment_method) == (
        -45000,
        3,  # Food delivery, by the SWIGGY rule
        PaymentMethod.UPI,
    )
    assert salary.category_id == 5 and salary.amount_paise == 8500000
    assert atm.category_id == 7
    assert instamart.category_id == 2  # longer rule beats SWIGGY
    assert chai.category_id is None  # no rule: Uncategorised
    # Masked: no long account/UPI numbers in anything we show or store.
    assert swiggy.description == "UPI-SWIGGY-swiggy@icici-XXXX8901"
    assert all("50100123456789" not in " ".join(row) for row in preview.sample_rows)


async def test_import_refuses_an_unconfirmed_guess(world: World) -> None:
    with pytest.raises(InvalidInputError, match="Confirm the column mapping") as exc:
        await world.service.commit(USER, upload(world, APRIL_CSV))
    assert exc.value.field == "mapping"
    assert world.transactions.rows == {}


async def test_import_saves_mapping_then_reimport_adds_nothing(world: World) -> None:
    record = await world.service.commit(
        USER, upload(world, APRIL_CSV, mapping=MAPPING, format_name="HDFC CSV")
    )
    assert (record.rows_in_file, record.rows_added, record.rows_duplicate) == (6, 6, 0)
    assert record.status is ImportStatus.COMPLETED
    stored = [t for _, t in world.transactions.rows.values()]
    assert {t.source for t in stored} == {TransactionSource.IMPORT}
    assert sum(t.amount_paise for t in stored) == -45000 + 8500000 - 200000 - 123456 - 12000

    # The layout is now known: the next file from this bank needs no mapping.
    (saved,) = world.formats.formats.values()
    assert saved.name == "HDFC CSV"
    assert saved.mapping.date_format == "%d/%m/%y"  # pinned to what was detected
    preview = await world.service.preview(USER, upload(world, APRIL_CSV))
    assert preview.mapping_source is MappingSource.SAVED
    assert preview.saved_format_name == "HDFC CSV"
    assert preview.count(RowStatus.DUPLICATE) == 6

    again = await world.service.commit(USER, upload(world, APRIL_CSV))
    assert (again.rows_added, again.rows_duplicate) == (0, 6)
    assert len(world.transactions.rows) == 6


async def test_same_statement_as_pdf_or_xlsx_is_recognised_as_duplicate(world: World) -> None:
    await world.service.commit(USER, upload(world, APRIL_CSV, mapping=MAPPING))
    pdf = await world.service.commit(
        USER, upload(world, pdf_bytes(APRIL), "april.pdf", mapping=MAPPING)
    )
    xlsx = await world.service.commit(
        USER, upload(world, xlsx_bytes(statement(APRIL)), "april.xlsx", mapping=MAPPING)
    )
    assert (pdf.rows_added, xlsx.rows_added) == (0, 0)


async def test_overlapping_statement_adds_only_the_new_rows(world: World) -> None:
    await world.service.commit(USER, upload(world, APRIL_CSV, mapping=MAPPING))
    record = await world.service.commit(
        USER, upload(world, csv_bytes(statement(APRIL_TO_MAY)), "may.csv")
    )
    assert (record.rows_in_file, record.rows_added, record.rows_duplicate) == (4, 2, 2)
    assert len(world.transactions.rows) == 8


async def test_rows_typed_in_by_hand_are_flagged_not_doubled(world: World) -> None:
    await world.transactions.add(
        USER,
        TransactionData(
            account_id=world.account_id,
            category_id=3,
            date=dt.date(2026, 4, 1),
            amount_paise=-45000,
            description="Swiggy dinner",
            payment_method=PaymentMethod.UPI,
            note=None,
            source=TransactionSource.MANUAL,
        ),
    )
    preview = await world.service.preview(USER, upload(world, APRIL_CSV, mapping=MAPPING))
    assert preview.rows[0].status is RowStatus.POSSIBLE_DUPLICATE
    assert preview.count(RowStatus.NEW) == 5

    record = await world.service.commit(USER, upload(world, APRIL_CSV, mapping=MAPPING))
    assert (record.rows_added, record.rows_skipped) == (5, 1)
    assert len(world.transactions.rows) == 6  # 1 typed + 5 imported


async def test_possible_duplicates_can_be_included_on_request(world: World) -> None:
    await world.transactions.add(
        USER,
        TransactionData(
            world.account_id,
            None,
            dt.date(2026, 4, 3),
            -6000,
            "chai",
            PaymentMethod.CASH,
            None,
            TransactionSource.MANUAL,
        ),
    )
    record = await world.service.commit(
        USER,
        upload(world, APRIL_CSV, mapping=MAPPING),
        include_possible_duplicates=True,
    )
    # Only ONE of the two ₹60 chai rows was flagged (one typed-in row explains one row).
    assert record.rows_added == 6


async def test_future_dates_and_broken_rows_are_reported_and_skipped(world: World) -> None:
    rows = [
        *APRIL[:1],
        ["01/01/27", "FUTURE", "R9", "", "10.00", "", ""],
        ["xx/04/26", "BROKEN", "R8", "", "10.00", "", ""],
    ]
    preview = await world.service.preview(
        USER, upload(world, csv_bytes(statement(rows)), mapping=MAPPING)
    )
    errors = [r for r in preview.rows if r.status is RowStatus.ERROR]
    assert [e.message for e in errors] == [
        "The date is in the future",
        "Could not read the date 'xx/04/26'",
    ]
    record = await world.service.commit(
        USER, upload(world, csv_bytes(statement(rows)), mapping=MAPPING)
    )
    assert (record.rows_in_file, record.rows_added, record.rows_skipped) == (3, 1, 2)


async def test_undo_removes_the_rows_and_keeps_the_record(world: World) -> None:
    record = await world.service.commit(USER, upload(world, APRIL_CSV, mapping=MAPPING))
    undone = await world.service.undo(USER, record.id)
    assert undone.status is ImportStatus.UNDONE
    assert world.transactions.rows == {}
    with pytest.raises(ConflictError):
        await world.service.undo(USER, record.id)
    with pytest.raises(NotFoundError):
        await world.service.undo(2, record.id)  # someone else's import
    # After an undo the same file can be imported again.
    again = await world.service.commit(USER, upload(world, APRIL_CSV))
    assert again.rows_added == 6
    assert [r.id for r in await world.service.history(USER)] == [again.id, record.id]


async def test_locked_pdf_flow(world: World) -> None:
    locked = pdf_bytes(APRIL, password="secret")
    with pytest.raises(PasswordRequiredError):
        await world.service.preview(USER, upload(world, locked, "april.pdf"))
    preview = await world.service.preview(
        USER, upload(world, locked, "april.pdf", password="secret")
    )
    assert preview.count(RowStatus.NEW) == 6


async def test_account_and_file_are_checked(world: World) -> None:
    with pytest.raises(InvalidInputError, match="Account not found"):
        await world.service.preview(
            USER, dataclasses.replace(upload(world, APRIL_CSV), account_id=99)
        )
    with pytest.raises(UnreadableFileError, match="empty"):
        await world.service.preview(USER, upload(world, b""))


async def test_unknown_layout_needs_the_user_to_choose(world: World) -> None:
    grid = [["Date", "Narration", "Mystery", "Other"], ["01/04/26", "X", "10", "5"]]
    preview = await world.service.preview(USER, upload(world, csv_bytes(grid)))
    assert preview.mapping_source is MappingSource.NONE
    assert preview.rows == []
    assert preview.headers == ["Date", "Narration", "Mystery", "Other"]
    with pytest.raises(InvalidInputError, match="Choose which columns"):
        await world.service.commit(USER, upload(world, csv_bytes(grid)))
    mapping = ColumnMapping(date=0, description=(1,), amount_mode=AmountMode.SIGNED, amount=2)
    record = await world.service.commit(USER, upload(world, csv_bytes(grid), mapping=mapping))
    assert record.rows_added == 1


def test_clean_filename() -> None:
    assert clean_filename(r"C:\Users\me\Acct_50100123456789_Apr.pdf") == "Acct_XXXX6789_Apr.pdf"
    assert clean_filename("../../etc/passwd") == "passwd"
    assert clean_filename("") == "statement"
