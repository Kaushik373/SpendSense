"""Rule categoriser and rule management."""

import pytest

from app.domain.entities import Category, CategoryRule
from app.domain.enums import CategoryKind, MatchType, RuleSource
from app.domain.errors import ConflictError, InvalidInputError, NotFoundError
from app.services.rules import CategoryRuleService, RuleCategoriser
from tests.fake_repos import InMemoryCategoryRepository, InMemoryCategoryRuleRepository

CATEGORIES = [
    Category(2, "Groceries", CategoryKind.EXPENSE, None, True),
    Category(3, "Food delivery", CategoryKind.EXPENSE, None, True),
    Category(5, "Salary", CategoryKind.INCOME, None, True),
    Category(7, "ATM withdrawal", CategoryKind.TRANSFER, None, True),
    Category(9, "Snacks", CategoryKind.EXPENSE, None, False),
]


def rule(
    id_: int, pattern: str, category_id: int, *, default: bool = True, exact: bool = False
) -> CategoryRule:
    match = MatchType.EXACT if exact else MatchType.CONTAINS
    source = RuleSource.SEED if default else RuleSource.MANUAL
    return CategoryRule(id_, pattern, match, category_id, source, default)


def categorise(rules: list[CategoryRule], text: str, amount: int = -100) -> int | None:
    return RuleCategoriser(rules, CATEGORIES).categorise(text, amount)


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("UPI-SWIGGY-swiggy@icici", 3),
        ("upi/swiggy/123", 3),  # case-insensitive
        ("SWIGGYX", None),  # whole words only
        ("MYSWIGGY", None),
        ("UPI-SWIGGY INSTAMART-x", 2),  # longest pattern wins
        ("SWIGGY   INSTAMART", 2),  # any spacing between words
    ],
)
def test_contains_rules_match_whole_words(text: str, expected: int | None) -> None:
    rules = [rule(1, "SWIGGY", 3), rule(2, "SWIGGY INSTAMART", 2)]
    assert categorise(rules, text) == expected


def test_your_rules_beat_built_in_ones() -> None:
    rules = [rule(1, "SWIGGY INSTAMART", 2), rule(2, "SWIGGY", 9, default=False)]
    assert categorise(rules, "SWIGGY INSTAMART") == 9


def test_direction_must_fit_the_category_kind() -> None:
    rules = [rule(1, "SWIGGY", 3), rule(2, "SALARY", 5), rule(3, "ATM", 7)]
    assert categorise(rules, "SWIGGY REFUND", amount=+100) is None  # refund is not food spend
    assert categorise(rules, "SALARY ADVANCE RECOVERY", amount=-100) is None
    assert categorise(rules, "ATM DEPOSIT", amount=+100) == 7  # transfers go either way


def test_exact_rules_match_the_whole_description() -> None:
    rules = [rule(1, "CHAI", 9, exact=True)]
    assert categorise(rules, " chai ") == 9
    assert categorise(rules, "CHAI POINT") is None


def test_rules_for_unknown_categories_are_ignored() -> None:
    assert categorise([rule(1, "SWIGGY", 999)], "SWIGGY") is None


@pytest.fixture
def service() -> CategoryRuleService:
    return CategoryRuleService(InMemoryCategoryRuleRepository(), InMemoryCategoryRepository())


async def test_add_rule_cleans_the_pattern(service: CategoryRuleService) -> None:
    added = await service.add_rule(1, "  chai   point ", MatchType.CONTAINS, 3)
    assert added.pattern == "CHAI POINT"
    assert added.source is RuleSource.MANUAL and not added.is_default
    rules = await service.list_rules(1)
    assert rules[0] == added  # yours first, then built-in
    assert all(r.is_default for r in rules[1:])


async def test_add_rule_validates(service: CategoryRuleService) -> None:
    with pytest.raises(InvalidInputError, match="Pattern"):
        await service.add_rule(1, " x ", MatchType.CONTAINS, 3)
    with pytest.raises(InvalidInputError, match="Category not found"):
        await service.add_rule(1, "CHAI", MatchType.CONTAINS, 999)
    await service.add_rule(1, "CHAI", MatchType.CONTAINS, 3)
    with pytest.raises(ConflictError):
        await service.add_rule(1, "chai", MatchType.CONTAINS, 2)


async def test_built_in_and_other_users_rules_cannot_be_deleted(
    service: CategoryRuleService,
) -> None:
    built_in = (await service.list_rules(1))[0]
    with pytest.raises(NotFoundError):
        await service.delete_rule(1, built_in.id)
    mine = await service.add_rule(1, "CHAI", MatchType.CONTAINS, 3)
    with pytest.raises(NotFoundError):
        await service.delete_rule(2, mine.id)
    await service.delete_rule(1, mine.id)
    assert mine not in await service.list_rules(1)
