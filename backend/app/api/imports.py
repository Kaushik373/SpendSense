"""Statement import: preview, import, history, undo.

Uploads are multipart forms (a file plus text fields). The file is read into memory once and
handed to the import service; it is never written to disk by us and never logged.
"""

from typing import Annotated

from fastapi import APIRouter, File, Form, UploadFile
from pydantic import ValidationError

from app.api.deps import CurrentUser, ImportServiceDep
from app.domain.enums import RowStatus
from app.domain.errors import InvalidInputError
from app.importers.base import MAX_FILE_BYTES, UnreadableFileError
from app.importers.normalise import DATE_FORMATS
from app.schemas.imports import ColumnMappingIO, ImportOut, ImportPreviewOut, PreviewRowOut
from app.services.imports import ImportPreview, StatementUpload

router = APIRouter(prefix="/api/imports", tags=["imports"])


async def _upload(
    file: UploadFile,
    account_id: int,
    password: str | None,
    mapping: str | None,
    format_name: str | None,
) -> StatementUpload:
    content = await file.read(MAX_FILE_BYTES + 1)  # +1 byte tells us it is too big
    if len(content) > MAX_FILE_BYTES:
        raise UnreadableFileError(f"The file is larger than {MAX_FILE_BYTES // 2**20} MB")
    parsed_mapping = None
    if mapping:
        try:
            parsed_mapping = ColumnMappingIO.model_validate_json(mapping).to_domain()
        except ValidationError as exc:
            raise InvalidInputError("mapping", "The column mapping is not valid") from exc
    return StatementUpload(
        account_id=account_id,
        filename=file.filename or "statement",
        content=content,
        password=password or None,
        mapping=parsed_mapping,
        format_name=format_name,
    )


# Form fields shared by preview and import.
FileField = Annotated[UploadFile, File(description="CSV, XLSX, XLS or PDF statement")]
AccountField = Annotated[int, Form()]
PasswordField = Annotated[str | None, Form(max_length=200, description="For locked PDFs")]
MappingField = Annotated[str | None, Form(max_length=2000, description="ColumnMapping as JSON")]
FormatNameField = Annotated[str | None, Form(max_length=100)]


@router.post("/preview", response_model=ImportPreviewOut)
async def preview_import(
    user: CurrentUser,
    imports: ImportServiceDep,
    file: FileField,
    account_id: AccountField,
    password: PasswordField = None,
    mapping: MappingField = None,
    format_name: FormatNameField = None,
) -> ImportPreviewOut:
    upload = await _upload(file, account_id, password, mapping, format_name)
    return _preview_out(await imports.preview(user.id, upload))


@router.post("", response_model=ImportOut, status_code=201)
async def import_statement(
    user: CurrentUser,
    imports: ImportServiceDep,
    file: FileField,
    account_id: AccountField,
    password: PasswordField = None,
    mapping: MappingField = None,
    format_name: FormatNameField = None,
    include_possible_duplicates: Annotated[bool, Form()] = False,
) -> ImportOut:
    upload = await _upload(file, account_id, password, mapping, format_name)
    record = await imports.commit(
        user.id, upload, include_possible_duplicates=include_possible_duplicates
    )
    return ImportOut.model_validate(record)


@router.get("", response_model=list[ImportOut])
async def list_imports(user: CurrentUser, imports: ImportServiceDep) -> list[ImportOut]:
    return [ImportOut.model_validate(r) for r in await imports.history(user.id)]


@router.post("/{import_id}/undo", response_model=ImportOut)
async def undo_import(import_id: int, user: CurrentUser, imports: ImportServiceDep) -> ImportOut:
    return ImportOut.model_validate(await imports.undo(user.id, import_id))


def _preview_out(p: ImportPreview) -> ImportPreviewOut:
    mapping = None
    if p.mapping is not None:
        mapping = ColumnMappingIO(
            **{
                **p.mapping.__dict__,
                "description": list(p.mapping.description),
            }
        )
    return ImportPreviewOut(
        file_type=p.file_type,
        headers=p.headers,
        sample_rows=p.sample_rows,
        saved_format_name=p.saved_format_name,
        mapping=mapping,
        mapping_source=p.mapping_source.value,
        date_formats=list(DATE_FORMATS),
        rows=[PreviewRowOut.model_validate(r) for r in p.rows],
        counts={status: p.count(status) for status in RowStatus},
        date_from=p.date_from,
        date_to=p.date_to,
    )
