import json
from typing import Optional

import httpx
from pydantic import BaseModel, StrictBool, StrictStr, ValidationError, validator

from payment_gateway_api.configs import BANK_TIMEOUT_IN_SECONDS
from payment_gateway_api.models import PaymentRequest


class BankError(Exception):
    pass


class BankAuthorization(BaseModel):
    authorized: StrictBool
    authorization_code: Optional[StrictStr] = None

    @validator("authorization_code")
    def transform_empty_authorization_code_to_none(cls, code: Optional[str]) -> Optional[str]:
        return code or None


class BankClient:
    def __init__(self,
                 base_url: str,
                 timeout: float = BANK_TIMEOUT_IN_SECONDS,
                 transport: Optional[httpx.BaseTransport] = None) -> None:
        self._client = httpx.Client(base_url=base_url,
                                    timeout=timeout, transport=transport)

    def authorize(self, payment: PaymentRequest) -> BankAuthorization:
        body = {
            "card_number": payment.card_number,
            "expiry_date": f"{payment.expiry_month:02d}/{payment.expiry_year}",
            "currency": payment.currency,
            "amount": payment.amount,
            "cvv": payment.cvv,
        }

        try:
            response = self._client.post("/payments", json=body)
        except httpx.HTTPError as error:
            raise BankError("could not reach the bank") from error

        if response.status_code != 200:
            raise BankError(f"bank returned HTTP code {response.status_code}")

        try:
            return BankAuthorization.parse_obj(response.json())
        except (json.JSONDecodeError, ValidationError) as error:
            raise BankError("bank returned an invalid response") from error
