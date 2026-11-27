import logging
from functools import lru_cache
from typing import Any, Dict
from uuid import uuid4

from fastapi import Depends, FastAPI, HTTPException, Request
from fastapi.encoders import jsonable_encoder
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

from payment_gateway_api import configs
from payment_gateway_api.bank_client import BankClient, BankError
from payment_gateway_api.models import (
    FieldError,
    Payment,
    PaymentRequest,
    PaymentResponse,
    PaymentStatus,
    RejectResponse
)
from payment_gateway_api.repository import PaymentsRepository


logger = logging.getLogger(__name__)

app = FastAPI()


@lru_cache()
def get_repository() -> PaymentsRepository:
    return PaymentsRepository()


@lru_cache()
def get_bank_client() -> BankClient:
    return BankClient(configs.BANK_URL)


def get_error_field_name(error: Dict[str, Any]) -> str:
    if error["type"] == "json_invalid":
        return "body"

    path = error["loc"][1:]
    names = [str(part) for part in path if part != "__root__"]
    if not names:
        return "body"
    return ".".join(names)


@app.exception_handler(RequestValidationError)
async def reject_invalid_request(request: Request, exc: RequestValidationError) -> JSONResponse:
    errors = [FieldError(field=get_error_field_name(error), message=error["msg"])
              for error in exc.errors()]
    return JSONResponse(status_code=400,
                        content=jsonable_encoder(RejectResponse(errors=errors)))


def to_payment_response(payment: Payment) -> PaymentResponse:
    return PaymentResponse(**payment.dict(exclude={"authorization_code"}))


@app.get("/")
async def ping() -> Dict[str, str]:
    return {"app": "payment-gateway-api"}


@app.post("/payments",
          responses={400: {"model": RejectResponse},
                     502: {"description": "No valid response from the acquiring bank"}})
def process_payment(payment_request: PaymentRequest,
                    repository: PaymentsRepository = Depends(get_repository),
                    bank_client: BankClient = Depends(get_bank_client)) -> PaymentResponse:
    try:
        authorization = bank_client.authorize(payment_request)
    except BankError as error:
        logger.warning("Bank call failed: %s", error)
        raise HTTPException(status_code=502,
                            detail="No valid response from the acquiring bank") from error

    if authorization.authorized:
        status = PaymentStatus.AUTHORIZED
    else:
        status = PaymentStatus.DECLINED

    payment = Payment(
        id=str(uuid4()),
        status=status,
        last_four_card_digits=payment_request.card_number[-4:],
        expiry_month=payment_request.expiry_month,
        expiry_year=payment_request.expiry_year,
        currency=payment_request.currency,
        amount=payment_request.amount,
        authorization_code=authorization.authorization_code,
    )
    repository.save(payment)
    return to_payment_response(payment)


@app.get("/payments/{payment_id}", responses={404: {"description": "Payment not found"}})
def get_payment(payment_id: str,
                repository: PaymentsRepository = Depends(get_repository)) -> PaymentResponse:
    payment = repository.get(payment_id)
    if payment is None:
        raise HTTPException(status_code=404, detail="Payment not found")
    return to_payment_response(payment)
