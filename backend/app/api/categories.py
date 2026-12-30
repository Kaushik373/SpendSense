"""Categories: the built-in tree plus the user's own (read-only in M1)."""

from fastapi import APIRouter

from app.api.deps import CategoryServiceDep, CurrentUser
from app.schemas.ledger import CategoryOut

router = APIRouter(prefix="/api/categories", tags=["categories"])


@router.get("", response_model=list[CategoryOut])
async def list_categories(user: CurrentUser, service: CategoryServiceDep) -> list[CategoryOut]:
    return [CategoryOut.model_validate(c) for c in await service.list_categories(user.id)]
