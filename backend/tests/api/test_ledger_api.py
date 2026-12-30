"""Accounts, categories and transactions over HTTP, with in-memory repositories."""

from typing import Any

import pytest
from fastapi.testclient import TestClient

DELIVERY, SALARY, FOOD = 3, 5, 1  # category ids in InMemoryCategoryRepository


@pytest.fixture
def account_id(logged_in: TestClient) -> int:
    response = logged_in.post(
        "/api/accounts", json={"name": "HDFC Savings", "type": "bank", "last4": "1234"}
    )
    assert response.status_code == 201
    return response.json()["id"]


def spend(account_id: int, **overrides: Any) -> dict[str, Any]:
    return {
        "account_id": account_id,
        "category_id": DELIVERY,
        "date": "2026-12-29",
        "amount": "250.50",
        "direction": "out",
        "description": "Swiggy",
        "payment_method": "upi",
        **overrides,
    }


# -------------------------------------------------------------------- accounts


def test_account_create_list_and_archive(logged_in: TestClient, account_id: int) -> None:
    assert [a["name"] for a in logged_in.get("/api/accounts").json()] == ["HDFC Savings"]
    archived = logged_in.put(
        f"/api/accounts/{account_id}",
        json={"name": "HDFC Savings", "type": "bank", "archived": True},
    )
    assert archived.json()["archived"] is True
    assert logged_in.get("/api/accounts").json() == []
    assert len(logged_in.get("/api/accounts?include_archived=true").json()) == 1


@pytest.mark.usefixtures("account_id")
def test_duplicate_account_is_409(logged_in: TestClient) -> None:
    response = logged_in.post("/api/accounts", json={"name": "HDFC Savings", "type": "bank"})
    assert response.status_code == 409


def test_full_account_number_is_refused(logged_in: TestClient) -> None:
    response = logged_in.post(
        "/api/accounts", json={"name": "Card", "type": "card", "last4": "4111111111111111"}
    )
    assert response.status_code == 422


# ------------------------------------------------------------------ categories


def test_categories_listed_as_tree(logged_in: TestClient) -> None:
    categories = logged_in.get("/api/categories").json()
    assert categories[0] == {
        "id": 1,
        "name": "Food & Dining",
        "kind": "expense",
        "parent_id": None,
        "is_default": True,
    }
    assert categories[1]["parent_id"] == 1


# ---------------------------------------------------------------- transactions


def test_create_get_update_delete(logged_in: TestClient, account_id: int) -> None:
    created = logged_in.post("/api/transactions", json=spend(account_id))
    assert created.status_code == 201
    body = created.json()
    assert body["amount_paise"] == -25050
    assert body["source"] == "manual"
    tx_url = f"/api/transactions/{body['id']}"

    assert logged_in.get(tx_url).json()["description"] == "Swiggy"

    updated = logged_in.put(tx_url, json=spend(account_id, amount="300", note="team lunch"))
    assert (updated.json()["amount_paise"], updated.json()["note"]) == (-30000, "team lunch")

    assert logged_in.delete(tx_url).status_code == 204
    assert logged_in.get(tx_url).status_code == 404
    assert logged_in.delete(tx_url).status_code == 404


def test_list_with_filters_and_totals(logged_in: TestClient, account_id: int) -> None:
    logged_in.post("/api/transactions", json=spend(account_id))
    logged_in.post(
        "/api/transactions",
        json=spend(
            account_id,
            category_id=SALARY,
            direction="in",
            amount="50000",
            description="Salary",
            date="2026-12-01",
            payment_method="netbanking",
        ),
    )
    everything = logged_in.get("/api/transactions").json()
    assert everything["total_count"] == 2
    assert (everything["total_out_paise"], everything["total_in_paise"]) == (25050, 5000000)

    food = logged_in.get(f"/api/transactions?category_id={FOOD}").json()
    assert [t["description"] for t in food["items"]] == ["Swiggy"]

    december_start = logged_in.get("/api/transactions?date_to=2026-12-10&q=sal").json()
    assert [t["description"] for t in december_start["items"]] == ["Salary"]


def test_business_rule_error_names_the_field(logged_in: TestClient, account_id: int) -> None:
    response = logged_in.post(
        "/api/transactions", json=spend(account_id, category_id=SALARY)
    )  # income category for money out
    assert response.status_code == 422
    assert response.json()["field"] == "category_id"


@pytest.mark.parametrize("bad_amount", [250.5, 250])
def test_amount_must_be_a_string(logged_in: TestClient, account_id: int, bad_amount: float) -> None:
    # JSON numbers become floats; money must arrive as text.
    response = logged_in.post("/api/transactions", json=spend(account_id, amount=bad_amount))
    assert response.status_code == 422


def test_bad_page_size(logged_in: TestClient) -> None:
    response = logged_in.get("/api/transactions?page_size=500")
    assert response.status_code == 422
    assert response.json()["field"] == "page_size"
