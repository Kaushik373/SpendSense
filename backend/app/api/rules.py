"""Category rules: list (yours + built-in), add, delete yours."""

from fastapi import APIRouter, Response

from app.api.deps import CategoryRuleServiceDep, CurrentUser
from app.schemas.imports import RuleIn, RuleOut

router = APIRouter(prefix="/api/rules", tags=["rules"])


@router.get("", response_model=list[RuleOut])
async def list_rules(user: CurrentUser, rules: CategoryRuleServiceDep) -> list[RuleOut]:
    return [RuleOut.model_validate(r) for r in await rules.list_rules(user.id)]


@router.post("", response_model=RuleOut, status_code=201)
async def add_rule(body: RuleIn, user: CurrentUser, rules: CategoryRuleServiceDep) -> RuleOut:
    rule = await rules.add_rule(user.id, body.pattern, body.match_type, body.category_id)
    return RuleOut.model_validate(rule)


@router.delete("/{rule_id}", status_code=204)
async def delete_rule(rule_id: int, user: CurrentUser, rules: CategoryRuleServiceDep) -> Response:
    await rules.delete_rule(user.id, rule_id)
    return Response(status_code=204)
