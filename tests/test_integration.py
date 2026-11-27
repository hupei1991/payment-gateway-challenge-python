from datetime import date

import httpx
import pytest
from fastapi.testclient import TestClient

from payment_gateway_api import configs
from payment_gateway_api.app import app, get_repository


def simulator_is_running():
    try:
        httpx.get(configs.BANK_URL, timeout=1)
    except httpx.HTTPError:
        return False
    return True


pytestmark = pytest.mark.skipif(not simulator_is_running(),
                                reason="simulated banking service is not running")


NEXT_YEAR = date.today().year + 1

client = TestClient(app)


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


def test_card_ending_in_odd_digit_is_authorized_and_can_be_retrieved():
    response = client.post("/payments", json=get_valid_payload(card_number="2222405343248877"))

    assert response.status_code == 200
    created = response.json()
    assert created["status"] == "Authorized"
    assert created["last_four_card_digits"] == "8877"
    payment = get_repository().get(created["id"])
    assert payment is not None
    assert payment.authorization_code is not None

    retrieved = client.get(f"/payments/{created['id']}")

    assert retrieved.status_code == 200
    assert retrieved.json() == created


def test_card_ending_in_even_digit_is_declined():
    response = client.post("/payments", json=get_valid_payload(card_number="2222405343248872"))

    assert response.status_code == 200
    created = response.json()
    assert created["status"] == "Declined"
    payment = get_repository().get(created["id"])
    assert payment is not None
    assert payment.authorization_code is None


def test_card_ending_in_zero_returns_502():
    response = client.post("/payments", json=get_valid_payload(card_number="2222405343248870"))

    assert response.status_code == 502
    assert response.json() == {"detail": "No valid response from the acquiring bank"}
