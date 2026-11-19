from typing import Dict, Optional

from payment_gateway_api.models import Payment


class PaymentsRepository:
    def __init__(self) -> None:
        self._payments: Dict[str, Payment] = {}

    def save(self, payment: Payment) -> None:
        self._payments[payment.id] = payment

    def get(self, payment_id: str) -> Optional[Payment]:
        return self._payments.get(payment_id)
