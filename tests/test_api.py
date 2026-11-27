from datetime import date

import pytest
from fastapi.testclient import TestClient

from payment_gateway_api.app import app, get_bank_client, get_error_field_name, get_repository
from payment_gateway_api.bank_client import BankAuthorization, BankError
from payment_gateway_api.repository import PaymentsRepository


NEXT_YEAR = date.today().year + 1


def get_valid_payload(**overrides):
    payload = {
        "card_number": "2222405343248877",
        "expiry_month": 4,
        "expiry_year": NEXT_YEAR,
        "currency": "GBP",
        "amount": 100,
        "cvv": "123",
    }
    payload.update(overrides)
    return payload


class FakeBank:
    def __init__(self):
        self.result = BankAuthorization(authorized=True, authorization_code="auth-code-1")
        self.error = None
        self.requests = []

    def authorize(self, payment_request):
        self.requests.append(payment_request)
        if self.error is not None:
            raise self.error
        return self.result


@pytest.fixture
def repository():
    return PaymentsRepository()


@pytest.fixture
def bank():
    return FakeBank()


@pytest.fixture
def client(repository, bank):
    app.dependency_overrides[get_repository] = lambda: repository
    app.dependency_overrides[get_bank_client] = lambda: bank
    yield TestClient(app)
    app.dependency_overrides.clear()


def test_authorized_payment(client, bank):
    response = client.post("/payments", json=get_valid_payload())

    assert response.status_code == 200
    body = response.json()
    assert body == {
        "id": body["id"],
        "status": "Authorized",
        "last_four_card_digits": "8877",
        "expiry_month": 4,
        "expiry_year": NEXT_YEAR,
        "currency": "GBP",
        "amount": 100,
    }
    assert len(bank.requests) == 1
    assert bank.requests[0].card_number == "2222405343248877"


def test_declined_payment(client, bank):
    bank.result = BankAuthorization(authorized=False)

    response = client.post("/payments", json=get_valid_payload())

    assert response.status_code == 200
    assert response.json()["status"] == "Declined"


def test_authorization_code_is_stored_but_not_returned(client, repository):
    body = client.post("/payments", json=get_valid_payload()).json()

    assert "authorization_code" not in body
    assert repository.get(body["id"]).authorization_code == "auth-code-1"


def test_invalid_request_is_rejected_without_calling_bank(client, bank):
    payload = get_valid_payload(card_number="2222405343248", cvv="12")

    response = client.post("/payments", json=payload)

    assert response.status_code == 400
    assert response.json() == {
        "status": "Rejected",
        "errors": [
            {"field": "card_number",
             "message": "card number has to be numeric, and between 14 to 19 digits"},
            {"field": "cvv", "message": "CVV has to be numeric, and between 3 to 4 digits"},
        ],
    }
    assert "2222405343248" not in response.text
    assert bank.requests == []


def test_missing_field_is_rejected(client):
    payload = get_valid_payload()
    del payload["cvv"]

    response = client.post("/payments", json=payload)

    assert response.status_code == 400
    assert response.json()["errors"] == [{"field": "cvv", "message": "field required"}]


def test_invalid_json_is_rejected(client):
    response = client.post("/payments", content='{"card_number": "2222405343248877",',
                           headers={"Content-Type": "application/json"})

    assert response.status_code == 400
    assert response.json()["errors"] == [{"field": "body", "message": "JSON decode error"}]
    assert "2222405343248877" not in response.text


def test_body_that_is_not_an_object_is_rejected(client):
    response = client.post("/payments", json=[1, 2, 3])

    assert response.status_code == 400
    assert response.json()["errors"] == [{"field": "body", "message": "value is not a valid dict"}]


def test_bank_error_returns_502_and_saves_nothing(client, bank, repository, monkeypatch, caplog):
    bank.error = BankError("bank returned HTTP code 503")
    saved = []
    monkeypatch.setattr(repository, "save", saved.append)

    response = client.post("/payments", json=get_valid_payload())

    assert response.status_code == 502
    assert response.json() == {"detail": "No valid response from the acquiring bank"}
    assert saved == []
    assert "bank returned HTTP code 503" in caplog.text
    assert "2222405343248877" not in caplog.text


def test_payment_can_be_retrieved(client):
    created = client.post("/payments", json=get_valid_payload()).json()

    response = client.get(f"/payments/{created['id']}")

    assert response.status_code == 200
    assert response.json() == created


def test_declined_payment_can_be_retrieved(client, bank):
    bank.result = BankAuthorization(authorized=False)
    created = client.post("/payments", json=get_valid_payload()).json()

    response = client.get(f"/payments/{created['id']}")

    assert response.status_code == 200
    assert response.json()["status"] == "Declined"


def test_unknown_payment_returns_404(client):
    response = client.get("/payments/does-not-exist")

    assert response.status_code == 404
    assert response.json() == {"detail": "Payment not found"}


def test_dependencies_are_created_once():
    assert get_repository() is get_repository()
    assert get_bank_client() is get_bank_client()


@pytest.mark.parametrize("error, expected", [
    ({"loc": ("body", "cvv"), "type": "value_error.missing"}, "cvv"),
    ({"loc": ("body", 14), "type": "json_invalid"}, "body"),
    ({"loc": ("body",), "type": "type_error.dict"}, "body"),
    ({"loc": ("body", "address", "city"), "type": "type_error"}, "address.city"),
    ({"loc": ("body", "amounts", 1), "type": "type_error.integer"}, "amounts.1"),
    ({"loc": ("body", "__root__"), "type": "value_error"}, "body"),
])
def test_get_error_field_name(error, expected):
    assert get_error_field_name(error) == expected
