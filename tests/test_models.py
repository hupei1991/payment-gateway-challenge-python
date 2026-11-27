from datetime import date

import pytest
from pydantic import ValidationError

from payment_gateway_api.models import PaymentRequest, month_year_is_before_today

TODAY = date.today()
NEXT_YEAR = TODAY.year + 1
LAST_YEAR = TODAY.year - 1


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


def get_rejected_fields(payload):
    with pytest.raises(ValidationError) as exc_info:
        PaymentRequest(**payload)
    rejected_fields = set()
    for error in exc_info.value.errors():
        rejected_fields.add(error["loc"][0])
    return rejected_fields


def test_valid_request_is_accepted():
    request = PaymentRequest(**get_valid_payload())
    assert request.dict() == get_valid_payload()


@pytest.mark.parametrize("field, value", [
    ("card_number", "2" * 14),
    ("card_number", "2" * 19),
    ("expiry_month", 1),
    ("expiry_month", 12),
    ("expiry_year", NEXT_YEAR),
    ("currency", "GBP"),
    ("currency", "USD"),
    ("currency", "EUR"),
    ("amount", 1),
    ("cvv", "123"),
    ("cvv", "1234"),
])
def test_valid_values_is_accepted(field, value):
    request = PaymentRequest(**get_valid_payload(**{field: value}))
    assert getattr(request, field) == value


def test_card_expiring_same_month_and_year_is_not_expired():
    request = PaymentRequest(**get_valid_payload(expiry_month=TODAY.month, expiry_year=TODAY.year))
    assert request.expiry_month == TODAY.month
    assert request.expiry_year == TODAY.year


@pytest.mark.parametrize("field, value", [
    ("card_number", "2" * 13),
    ("card_number", "2" * 20),
    ("card_number", "2222405343248abc"),
    ("card_number", "2222 4053 4324 8877"),
    ("card_number", 2222405343248877),
    ("expiry_month", -1),
    ("expiry_month", 0),
    ("expiry_month", 13),
    ("expiry_year", LAST_YEAR),
    ("currency", "JPY"),
    ("currency", "gbp"),
    ("amount", 0),
    ("amount", -1),
    ("amount", 1.5),
    ("amount", "100"),
    ("cvv", "12"),
    ("cvv", "12345"),
    ("cvv", "bla"),
    ("cvv", 123)
])
def test_invalid_values_are_rejected(field, value):
    rejected_fields = get_rejected_fields(get_valid_payload(**{field: value}))
    assert rejected_fields == {field}


# test that if a field is missing, the request is rejected and the missing field is reported in the error
@pytest.mark.parametrize("field", [
    "card_number", "expiry_month", "expiry_year", "currency", "amount", "cvv",
])
def test_missing_field_is_rejected(field):
    payload = get_valid_payload()
    del payload[field]
    assert get_rejected_fields(payload) == {field}


def test_all_invalid_fields_are_reported():
    payload = get_valid_payload(
        card_number="2" * 13,
        expiry_month=13,
        expiry_year=LAST_YEAR,
        currency="JPY",
        amount=-1,
        cvv="12"
    )
    rejected_fields = get_rejected_fields(payload)
    assert rejected_fields == {"card_number", "expiry_month", "currency", "amount", "cvv"}


@pytest.mark.parametrize("month, year, expected", [
    (11, 2026, False),
    (12, 2026, False),
    (1, 2027, False),
    (10, 2026, True),
    (12, 2025, True),
])
def test_month_year_is_before_today(month, year, expected):
    assert month_year_is_before_today(month, year, today=date(2026, 11, 14)) is expected
