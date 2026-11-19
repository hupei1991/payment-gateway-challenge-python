import pytest

from payment_gateway_api.models import Payment, PaymentStatus
from payment_gateway_api.repository import PaymentsRepository


def make_payment(**overrides):
    fields = {
        "id": "payment-1",
        "status": PaymentStatus.AUTHORIZED,
        "last_four_card_digits": "8877",
        "expiry_month": 4,
        "expiry_year": 2030,
        "currency": "GBP",
        "amount": 100,
        "authorization_code": "test-auth-code-1",
    }
    fields.update(overrides)
    return Payment(**fields)


@pytest.fixture
def repository():
    return PaymentsRepository()


def test_added_payment_can_be_retrieved(repository):
    payment = make_payment()

    repository.save(payment)

    assert repository.get("payment-1") == payment


def test_unknown_id_returns_none(repository):
    assert repository.get("payment-1-nonexistent") is None


def test_each_payment_is_stored_under_its_own_id(repository):
    authorized = make_payment(id="payment-1")
    declined = make_payment(id="payment-2", status=PaymentStatus.DECLINED, authorization_code=None)

    repository.save(authorized)
    repository.save(declined)

    assert repository.get("payment-1") == authorized
    assert repository.get("payment-2") == declined


def test_payment_model_has_no_card_number_or_cvv_field():
    assert "card_number" not in Payment.__fields__
    assert "cvv" not in Payment.__fields__


def test_card_number_and_cvv_are_dropped_if_passed_by_mistake():
    payment = make_payment(card_number="2222405343248877", cvv="123")

    assert "card_number" not in payment.dict()
    assert "cvv" not in payment.dict()
