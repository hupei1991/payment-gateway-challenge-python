import json
from datetime import date

import httpx
import pytest

from payment_gateway_api.bank_client import BankAuthorization, BankClient, BankError
from payment_gateway_api.models import PaymentRequest


NEXT_YEAR = date.today().year + 1


def get_request(**overrides):
    fields = {
        "card_number": "2222333344445555",
        "expiry_month": 4,
        "expiry_year": NEXT_YEAR,
        "currency": "GBP",
        "amount": 100,
        "cvv": "123"
    }

    fields.update(overrides)
    return PaymentRequest(**fields)


def make_client(handler):
    return BankClient("http://testbank.com", transport=httpx.MockTransport(handler))


def test_payment_is_sent_in_the_bank_format():
    sent = []

    def handler(request):
        sent.append(request)
        return httpx.Response(200, json={"authorized": True, "authorization_code": "code-1"})

    make_client(handler).authorize(get_request())

    assert len(sent) == 1
    assert sent[0].method == "POST"
    assert sent[0].url == "http://testbank.com/payments"
    assert json.loads(sent[0].content) == {
        "card_number": "2222333344445555",
        "expiry_date": f"04/{NEXT_YEAR}",
        "currency": "GBP",
        "amount": 100,
        "cvv": "123"
    }


def test_authorized_payment():
    client = make_client(lambda request: httpx.Response(
        200, json={"authorized": True, "authorization_code": "code-1"}
    ))

    result = client.authorize(get_request())

    assert result == BankAuthorization(authorized=True, authorization_code="code-1")


def test_declined_payment_has_no_authorization_code():
    client = make_client(lambda request: httpx.Response(
        200, json={"authorized": False, "authorization_code": ""}
    ))

    result = client.authorize(get_request())

    assert result.authorized is False
    assert result.authorization_code is None


@pytest.mark.parametrize("status_code", [400, 500, 503])
def test_error_status_raises_bank_error(status_code):
    client = make_client(lambda request: httpx.Response(status_code, json={}))

    with pytest.raises(BankError):
        client.authorize(get_request())


@pytest.mark.parametrize("error_class", [httpx.ConnectError, httpx.ReadTimeout])
def test_network_error_raises_bank_error(error_class):
    def handler(request):
        raise error_class("simulated network error", request=request)

    with pytest.raises(BankError) as exc_info:
        make_client(handler).authorize(get_request())

    assert isinstance(exc_info.value.__cause__, error_class)


@pytest.mark.parametrize("response_body", [
    {"text": "<html></html>"},
    {"json": {}},
    {"json": {"authorized": "yes"}},
    {"json": []}
], ids=["not-json", "empty-object", "authorized-not-bool", "list"])
def test_invalid_response_raises_bank_error(response_body):
    client = make_client(lambda request: httpx.Response(200, **response_body))

    with pytest.raises(BankError):
        client.authorize(get_request())
