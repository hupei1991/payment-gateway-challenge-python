from datetime import date
from enum import Enum
import re
from typing import Any, Dict, List, Optional

from pydantic import BaseModel, StrictInt, StrictStr, validator

from payment_gateway_api.configs import SUPPORTED_CURRENCIES


CARD_NUMBER_PATTERN = re.compile(r"[0-9]{14,19}")
CVV_PATTERN = re.compile(r"[0-9]{3,4}")


def month_year_is_before_today(month: int, year: int, today: date) -> bool:
    return (today.year, today.month) > (year, month)


class PaymentRequest(BaseModel):
    card_number: StrictStr
    expiry_month: StrictInt
    expiry_year: StrictInt
    currency: StrictStr
    amount: StrictInt
    cvv: StrictStr

    @validator("card_number")
    def card_number_must_be_numeric_and_between_14_to_19_digits(cls, card_number: str) -> str:
        if CARD_NUMBER_PATTERN.fullmatch(card_number) is None:
            raise ValueError("card number has to be numeric, and between 14 to 19 digits")
        return card_number

    @validator("expiry_month")
    def expiry_month_must_be_between_1_to_12(cls, month: int) -> int:
        if not 1 <= month <= 12:
            raise ValueError("expiry month must be between 1 and 12")
        return month

    @validator("expiry_year")
    def card_must_not_be_expired(cls, year: int, values: Dict[str, Any]) -> int:
        month = values.get("expiry_month")
        if month is not None and month_year_is_before_today(month, year, date.today()):
            raise ValueError("card has expired")
        return year

    @validator("currency")
    def currency_must_be_supported(cls, currency: str) -> str:
        if currency not in SUPPORTED_CURRENCIES:
            raise ValueError(f"{currency} is not a supported currency")
        return currency

    @validator("amount")
    def amount_must_be_positive(cls, amount: int) -> int:
        if amount <= 0:
            raise ValueError("amount must be a positive integer")
        return amount

    @validator("cvv")
    def cvv_must_be_numeric_and_between_3_to_4_digits(cls, cvv: str) -> str:
        if CVV_PATTERN.fullmatch(cvv) is None:
            raise ValueError("CVV has to be numeric, and between 3 to 4 digits")
        return cvv


class PaymentStatus(str, Enum):
    AUTHORIZED = "Authorized"
    DECLINED = "Declined"
    REJECTED = "Rejected"


class Payment(BaseModel):
    id: StrictStr
    status: PaymentStatus
    last_four_card_digits: StrictStr
    expiry_month: StrictInt
    expiry_year: StrictInt
    currency: StrictStr
    amount: StrictInt
    authorization_code: Optional[StrictStr] = None


class PaymentResponse(BaseModel):
    id: StrictStr
    status: PaymentStatus
    last_four_card_digits: StrictStr
    expiry_month: StrictInt
    expiry_year: StrictInt
    currency: StrictStr
    amount: StrictInt


class FieldError(BaseModel):
    field: StrictStr
    message: StrictStr


class RejectResponse(BaseModel):
    status: PaymentStatus = PaymentStatus.REJECTED
    errors: List[FieldError]
