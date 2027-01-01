"""HTTP shapes for statement import and category rules."""

import datetime as dt

from pydantic import BaseModel, ConfigDict, Field

from app.domain.entities import ColumnMapping
from app.domain.enums import (
    AmountMode,
    FileType,
    ImportStatus,
    MatchType,
    PaymentMethod,
    RowStatus,
    RuleSource,
)


class _FromEntity(BaseModel):
    model_config = ConfigDict(from_attributes=True)


class ColumnMappingIO(_FromEntity):
    """Column positions are 0-based indexes into `headers`."""

    model_config = ConfigDict(from_attributes=True, extra="forbid")

    date: int = Field(ge=0)
    description: list[int] = Field(min_length=1, max_length=3)
    amount_mode: AmountMode
    debit: int | None = Field(default=None, ge=0)
    credit: int | None = Field(default=None, ge=0)
    amount: int | None = Field(default=None, ge=0)
    type_column: int | None = Field(default=None, ge=0)
    negative_is_debit: bool = True
    reference: int | None = Field(default=None, ge=0)
    date_format: str | None = Field(default=None, max_length=20)

    def to_domain(self) -> ColumnMapping:
        return ColumnMapping(**{**self.model_dump(), "description": tuple(self.description)})


class PreviewRowOut(_FromEntity):
    line: int
    date: dt.date | None
    amount_paise: int | None
    description: str
    category_id: int | None
    payment_method: PaymentMethod | None
    status: RowStatus
    message: str | None


class ImportPreviewOut(BaseModel):
    file_type: FileType
    headers: list[str]
    sample_rows: list[list[str]]
    saved_format_name: str | None
    mapping: ColumnMappingIO | None
    mapping_source: str = Field(description="saved | given | suggested | none")
    date_formats: list[str] = Field(description="Date formats the mapping may name")
    rows: list[PreviewRowOut]
    counts: dict[RowStatus, int]
    date_from: dt.date | None
    date_to: dt.date | None


class ImportOut(_FromEntity):
    id: int
    account_id: int
    filename: str
    file_type: FileType
    status: ImportStatus
    rows_in_file: int
    rows_added: int
    rows_duplicate: int
    rows_skipped: int
    date_from: dt.date | None
    date_to: dt.date | None
    created_at: dt.datetime


class RuleIn(BaseModel):
    pattern: str = Field(max_length=100, examples=["CHAI POINT"])
    match_type: MatchType = MatchType.CONTAINS
    category_id: int


class RuleOut(_FromEntity):
    id: int
    pattern: str
    match_type: MatchType
    category_id: int
    source: RuleSource
    is_default: bool
