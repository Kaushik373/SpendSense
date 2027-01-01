"""Category rules: manage them, and use them to categorise statement rows.

RuleCategoriser is the first link of the categoriser chain (Chain of Responsibility): rules are
cheap and exact, so they go first. M7 adds "nearest known merchant" (embeddings) and then one
batched LLM call for whatever rules and embeddings could not place. A row no link can place
stays Uncategorised (category NULL), which is also how imports work with no LLM at all.
"""

import re
from typing import Protocol

from app.domain.entities import Category, CategoryRule, CategoryRuleData
from app.domain.enums import CategoryKind, MatchType, RuleSource
from app.domain.errors import InvalidInputError, NotFoundError
from app.domain.repositories import CategoryRepository, CategoryRuleRepository

MIN_PATTERN_LENGTH = 2
MAX_PATTERN_LENGTH = 100


class Categoriser(Protocol):
    def categorise(self, description: str, amount_paise: int) -> int | None:
        """A category id, or None if this categoriser cannot tell."""
        ...


class RuleCategoriser:
    """Matches descriptions against rules, on whole words, case-insensitively.

    Order: your own rules first (so they override the built-ins), then longer patterns first
    (more specific: "SWIGGY INSTAMART" before "SWIGGY"). A rule only applies if its category
    fits the direction: an expense category never lands on money coming in (a Swiggy refund
    is not food spending), an income category never on money going out.
    """

    def __init__(self, rules: list[CategoryRule], categories: list[Category]) -> None:
        kinds = {c.id: c.kind for c in categories}
        ordered = sorted(rules, key=lambda r: (r.is_default, -len(r.pattern), r.id))
        self._rules = [
            (rule.category_id, kinds[rule.category_id], _compile(rule))
            for rule in ordered
            if rule.category_id in kinds
        ]

    def categorise(self, description: str, amount_paise: int) -> int | None:
        text = " ".join(description.upper().split())
        for category_id, kind, regex in self._rules:
            if kind is CategoryKind.EXPENSE and amount_paise > 0:
                continue
            if kind is CategoryKind.INCOME and amount_paise < 0:
                continue
            if regex.search(text):
                return category_id
        return None


def _compile(rule: CategoryRule) -> re.Pattern[str]:
    # Words of the pattern separated by any spaces; "whole word" = no letter/digit touching it,
    # so "OLA" matches "UPI/OLA/..." and "OLA CABS", but not "COCA COLA".
    body = r"\s+".join(re.escape(word) for word in rule.pattern.split())
    if rule.match_type is MatchType.EXACT:
        return re.compile(rf"^{body}$")
    return re.compile(rf"(?<![A-Z0-9]){body}(?![A-Z0-9])")


def clean_pattern(pattern: str) -> str:
    return " ".join(pattern.upper().split())


class CategoryRuleService:
    def __init__(self, rules: CategoryRuleRepository, categories: CategoryRepository) -> None:
        self._rules = rules
        self._categories = categories

    async def list_rules(self, user_id: int) -> list[CategoryRule]:
        """Your rules first, then the built-in ones; each group A-Z."""
        rules = await self._rules.list_for_user(user_id)
        return sorted(rules, key=lambda r: (r.is_default, r.pattern))

    async def add_rule(
        self, user_id: int, pattern: str, match_type: MatchType, category_id: int
    ) -> CategoryRule:
        cleaned = clean_pattern(pattern)
        if not MIN_PATTERN_LENGTH <= len(cleaned) <= MAX_PATTERN_LENGTH:
            raise InvalidInputError(
                "pattern",
                f"Pattern must be {MIN_PATTERN_LENGTH} to {MAX_PATTERN_LENGTH} characters",
            )
        categories = await self._categories.list_visible(user_id)
        if not any(c.id == category_id for c in categories):
            raise InvalidInputError("category_id", "Category not found")
        data = CategoryRuleData(pattern=cleaned, match_type=match_type, category_id=category_id)
        return await self._rules.add(user_id, data, RuleSource.MANUAL)

    async def delete_rule(self, user_id: int, rule_id: int) -> None:
        if not await self._rules.delete(user_id, rule_id):
            raise NotFoundError("Rule not found (built-in rules cannot be deleted)")

    async def categoriser(self, user_id: int) -> RuleCategoriser:
        rules = await self._rules.list_for_user(user_id)
        return RuleCategoriser(rules, await self._categories.list_visible(user_id))
