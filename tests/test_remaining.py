import os
from decimal import Decimal

import pytest
from fastapi.testclient import TestClient

from app.config import currency_label, database_path
from app.currency_utils import as_money, parse_money, round_rupees, to_float
from app.db import get_group, insert_expense, insert_group, list_expenses
from app.exceptions import swallow
from app.main import create_app
from app.routes_expenses import _check_expense
from app.routes_groups import _require_name
from app.models import expense_payload, group_payload, transfer_payload
from app.notifications import format_summary
from app.settlement_engine import balances_for, settle


def test_config_helpers(monkeypatch, tmp_path):
    monkeypatch.delenv("SPLITBILL_DB", raising=False)
    monkeypatch.delenv("SPLITBILL_CURRENCY", raising=False)
    assert database_path() == "splitbill.db"
    assert currency_label() == "Rs"

    monkeypatch.setenv("SPLITBILL_DB", str(tmp_path / "config.db"))
    monkeypatch.setenv("SPLITBILL_CURRENCY", "₹")
    assert database_path() == str(tmp_path / "config.db")
    assert currency_label() == "₹"


def test_currency_helpers():
    assert parse_money("10.25") == Decimal("10.25")
    assert to_float("10.25") == 10.25
    assert round_rupees("10.25") == 10.25
    assert as_money("10.25") == "10.25"
    assert as_money(10.25) == 10.25

    for value in (None, True, "", "10", "10.999", "-1.00", "0.00", "Rs10.00"):
        with pytest.raises(ValueError):
            parse_money(value)


def test_models_and_notifications(monkeypatch):
    assert group_payload(1, "Trip", ["Asha"]) == {
        "id": 1,
        "name": "Trip",
        "participants": ["Asha"],
    }
    assert expense_payload(2, "Asha", "10.00", "cab", ["Asha"]) == {
        "id": 2,
        "payer": "Asha",
        "amount": "10.00",
        "description": "cab",
        "participants": ["Asha"],
    }
    assert transfer_payload("Asha", "Dev", "10.00") == {
        "from": "Asha",
        "to": "Dev",
        "amount": "10.00",
    }

    monkeypatch.setenv("CURRENCY", "Rs")
    assert format_summary("Trip", []) == "Trip is settled"
    assert format_summary("Trip", [{"from": "Asha", "to": "Dev", "amount": "10.00"}]) == (
        "Trip | Asha pays Dev Rs 10.00"
    )


def test_db_helpers_and_missing_group(tmp_path, monkeypatch):
    monkeypatch.setenv("SPLITBILL_DB", str(tmp_path / "db.db"))
    group_id = insert_group("Trip", ["Asha", "Dev"])
    assert get_group(group_id)["participants"] == ["Asha", "Dev"]
    assert get_group(999) is None

    expense_id = insert_expense(
        group_id,
        "Asha",
        "10.00",
        "cab",
        ["Asha", "Dev"],
    )
    assert expense_id > 0
    assert list_expenses(group_id)[0]["payer"] == "Asha"


def test_exception_handler_branches():
    @swallow
    def success():
        return "ok"

    @swallow
    def missing():
        raise LookupError("missing")

    @swallow
    def invalid():
        raise ValueError("amount")

    @swallow
    def broken():
        raise RuntimeError("broken")

    assert success() == "ok"
    assert missing().status_code == 404
    assert invalid().status_code == 400
    assert broken().status_code == 500


def test_settlement_helper_edges():
    assert balances_for([], ["Asha"]) == {"Asha": 0}
    assert settle([], ["Asha"]) == []

    expenses = [{
        "payer": "Asha",
        "amount": "10.00",
        "participants": ["Asha"],
    }]
    assert settle(expenses, ["Asha"]) == []

    with pytest.raises(ValueError):
        balances_for([{"payer": "Asha", "amount": "10.999", "participants": ["Asha"]}], ["Asha"])
    with pytest.raises(ValueError):
        balances_for([{"payer": "Asha", "amount": "-1.00", "participants": ["Asha"]}], ["Asha"])
    with pytest.raises(ValueError):
        balances_for([{"payer": "Asha", "amount": "abc", "participants": ["Asha"]}], ["Asha"])


def test_expense_route_validation(tmp_path, monkeypatch):
    monkeypatch.setenv("SPLITBILL_DB", os.path.join(tmp_path, "routes.db"))
    client = TestClient(create_app())

    missing = client.get("/groups/999/settlement")
    assert missing.status_code == 404
    assert client.get("/groups/999/summary").status_code == 404

    created = client.post(
        "/groups",
        json={"name": "Trip", "participants": ["Asha", "Dev"]},
    )
    group_id = created.json()["id"]

    invalid_requests = (
        {"payer": "", "amount": "10.00", "description": "cab"},
        {"payer": "Unknown", "amount": "10.00", "description": "cab"},
        {"payer": "Asha", "amount": "10.999", "description": "cab"},
        {"payer": "Asha", "amount": "10.00", "description": 123},
        {"payer": "Asha", "amount": "10.00", "participants": []},
        {"payer": "Asha", "amount": "10.00", "participants": ["Unknown"]},
        {"payer": "Asha", "amount": "10.00", "participants": ["Asha", "Asha"]},
    )
    for payload in invalid_requests:
        response = client.post(f"/groups/{group_id}/expenses", json=payload)
        assert response.status_code in (400, 422)

    assert client.post("/groups/999/expenses", json={}).status_code == 404

    response = client.post(
        f"/groups/{group_id}/expenses",
        json={"payer": "Asha", "amount": "10.00", "description": "cab"},
    )
    assert response.status_code == 201
    assert client.get(f"/groups/{group_id}/summary").status_code == 200


def test_direct_validation_guards():
    with pytest.raises(ValueError):
        _check_expense(None, ["Asha"])
    with pytest.raises(ValueError):
        _require_name(None)


def test_group_validation(tmp_path, monkeypatch):
    monkeypatch.setenv("SPLITBILL_DB", os.path.join(tmp_path, "groups.db"))
    client = TestClient(create_app())

    assert client.post("/groups", json={"name": "", "participants": ["Asha"]}).status_code in (400, 422)
    assert client.post("/groups", json={"name": "Trip", "participants": []}).status_code in (400, 422)
    assert client.post("/groups", json={"name": "Trip", "participants": [""]}).status_code in (400, 422)
    assert client.post("/groups", json={"name": "Trip", "participants": ["Asha", "Asha"]}).status_code in (400, 422)

    created = client.post("/groups", json={"name": "Trip", "participants": ["Asha"]})
    group_id = created.json()["id"]
    assert client.get(f"/groups/{group_id}").status_code == 200
    assert client.get("/groups/999").status_code == 404
