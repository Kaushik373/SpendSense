"""Import and rules endpoints: multipart uploads, errors with the right field, history, undo."""

import json

from fastapi.testclient import TestClient

from tests.fixtures.statements import APRIL, csv_bytes, pdf_bytes, statement

APRIL_CSV = csv_bytes(statement(APRIL))
MAPPING = {
    "date": 0,
    "description": [1],
    "amount_mode": "debit_credit",
    "debit": 4,
    "credit": 5,
    "reference": 2,
}


def _account(client: TestClient) -> int:
    response = client.post("/api/accounts", json={"name": "HDFC Savings", "type": "bank"})
    return response.json()["id"]


def _files(content: bytes, name: str = "april.csv") -> dict[str, tuple[str, bytes, str]]:
    return {"file": (name, content, "application/octet-stream")}


def test_import_needs_login(api: TestClient) -> None:
    response = api.post("/api/imports/preview", files=_files(APRIL_CSV), data={"account_id": "1"})
    assert response.status_code == 401


def test_preview_then_import_then_reimport(logged_in: TestClient) -> None:
    account_id = _account(logged_in)
    form = {"account_id": str(account_id)}

    preview = logged_in.post("/api/imports/preview", files=_files(APRIL_CSV), data=form)
    assert preview.status_code == 200
    body = preview.json()
    assert body["mapping_source"] == "suggested"
    assert body["mapping"]["debit"] == 4
    assert body["counts"] == {"new": 6, "duplicate": 0, "possible_duplicate": 0, "error": 0}
    assert body["rows"][0]["amount_paise"] == -45000
    assert body["rows"][0]["category_id"] == 3
    assert "%d/%m/%Y" in body["date_formats"]

    # Importing a guessed mapping is refused; sending the confirmed mapping works.
    refused = logged_in.post("/api/imports", files=_files(APRIL_CSV), data=form)
    assert refused.status_code == 422
    assert refused.json()["field"] == "mapping"

    confirmed = {**form, "mapping": json.dumps(MAPPING), "format_name": "HDFC CSV"}
    created = logged_in.post("/api/imports", files=_files(APRIL_CSV), data=confirmed)
    assert created.status_code == 201
    assert created.json()["rows_added"] == 6

    listed = logged_in.get("/api/transactions").json()
    assert listed["total_count"] == 6
    assert {t["source"] for t in listed["items"]} == {"import"}

    again = logged_in.post("/api/imports", files=_files(APRIL_CSV), data=form)
    assert again.status_code == 201
    assert (again.json()["rows_added"], again.json()["rows_duplicate"]) == (0, 6)

    history = logged_in.get("/api/imports").json()
    assert [h["rows_added"] for h in history] == [0, 6]

    undone = logged_in.post(f"/api/imports/{history[1]['id']}/undo")
    assert undone.status_code == 200 and undone.json()["status"] == "undone"
    assert logged_in.get("/api/transactions").json()["total_count"] == 0
    assert logged_in.post(f"/api/imports/{history[1]['id']}/undo").status_code == 409


def test_locked_pdf_asks_for_the_password(logged_in: TestClient) -> None:
    form = {"account_id": str(_account(logged_in))}
    files = _files(pdf_bytes(APRIL, password="secret"), "april.pdf")
    locked = logged_in.post("/api/imports/preview", files=files, data=form)
    assert locked.status_code == 422
    assert locked.json()["field"] == "password"
    # The password never appears in any response.
    wrong = logged_in.post("/api/imports/preview", files=files, data={**form, "password": "guess"})
    assert wrong.json()["field"] == "password" and "guess" not in wrong.text
    ok = logged_in.post("/api/imports/preview", files=files, data={**form, "password": "secret"})
    assert ok.status_code == 200 and ok.json()["counts"]["new"] == 6


def test_bad_inputs_name_the_field(logged_in: TestClient) -> None:
    form = {"account_id": str(_account(logged_in))}
    bad_mapping = logged_in.post(
        "/api/imports/preview", files=_files(APRIL_CSV), data={**form, "mapping": "{not json"}
    )
    assert bad_mapping.status_code == 422 and bad_mapping.json()["field"] == "mapping"

    wrong_type = logged_in.post("/api/imports/preview", files=_files(b"x", "a.docx"), data=form)
    assert wrong_type.status_code == 422 and wrong_type.json()["field"] == "file"

    no_account = logged_in.post(
        "/api/imports/preview", files=_files(APRIL_CSV), data={"account_id": "999"}
    )
    assert no_account.json()["field"] == "account_id"

    assert logged_in.post("/api/imports/999/undo").status_code == 404


def test_rules_endpoints(logged_in: TestClient) -> None:
    rules = logged_in.get("/api/rules").json()
    assert rules and all(r["is_default"] for r in rules)

    created = logged_in.post(
        "/api/rules", json={"pattern": "chai point", "match_type": "contains", "category_id": 3}
    )
    assert created.status_code == 201
    assert created.json()["pattern"] == "CHAI POINT"
    assert logged_in.get("/api/rules").json()[0]["pattern"] == "CHAI POINT"

    duplicate = logged_in.post("/api/rules", json={"pattern": "CHAI POINT", "category_id": 2})
    assert duplicate.status_code == 409

    # The new rule categorises the next import.
    form = {"account_id": str(_account(logged_in))}
    preview = logged_in.post("/api/imports/preview", files=_files(APRIL_CSV), data=form).json()
    chai = [r for r in preview["rows"] if "CHAI POINT" in r["description"]]
    assert {r["category_id"] for r in chai} == {3}

    assert logged_in.delete(f"/api/rules/{rules[0]['id']}").status_code == 404  # built-in
    assert logged_in.delete(f"/api/rules/{created.json()['id']}").status_code == 204
