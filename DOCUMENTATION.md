# Documentation

## API Definition

### `POST /payments`

#### Usage

Process a payment

#### Design Details

1. FastAPI validates the body with entity `PaymentRequest`
   - If invalid, `400` rejected. The bank is not called, and not stored in repository.
2. `BankClient` calls `authorize()` to send payment to the bank, with `expiry_date` in format of "MM/YYYY".
   - If there is no valid response, `BankClient` raises `BankError`. The gateway returns `502`, stores nothing, and logs the cause.
3. If authorized from the bank, return `Authorized`, else return `Declined`.
4. Call `PaymentsRepository.save()` to store the payment with only the last 4 digits.
5. Return `200` with the payment (`PaymentResponse`, without the authorization code).

#### Reqeuest

*Required fields:*

| Field | Data Type | Rule |
| --- | --- | --- |
| card_number | string | 14–19 digits, numeric only |
| expiry_month | integer | 1–12 |
| expiry_year | integer | The month and year must not be in the past. A card that expires this month is still valid |
| currency | string | `USD`, `GBP` or `EUR`, in upper case |
| amount | integer | Greater than 0, in the minor currency unit: `1050` means 10.50 |
| cvv | string | 3–4 digits, numeric only |

*Example:*

```json
{
  "card_number": "1111222233334444",
  "expiry_month": 4,
  "expiry_year": 2030,
  "currency": "USD",
  "amount": 100,
  "cvv": "123"
}
```

#### Response

*Response code and representations:*

| Status | When | Stored | Response Body |
| --- | --- | --- | --- |
| `200` | The bank authorized or declined the payment | Yes | Payment object, with `status` of `Authorized` or `Declined` |
| `400` | The request sent is invalid. The gateway would not call the bank | No | `status` in negative state, with error for each invalid field |
| `502` | The bank gave invalid response | No | A fixed message for failure reason |

*Example:*

`200`:

```json
{
  "id": "66797cc1-d8f8-4275-b17e-37340b777e83",
  "status": "Authorized",
  "last_four_card_digits": "8877",
  "expiry_month": 4,
  "expiry_year": 2030,
  "currency": "GBP",
  "amount": 100
}
```

`400`:

```json
{
  "status": "Rejected",
  "errors": [
    {"field": "card_number", "message": "card number has to be numeric, and between 14 to 19 digits"},
    {"field": "expiry_month", "message": "expiry month must be between 1 and 12"},
    {"field": "currency", "message": "JPY is not a supported currency"},
    {"field": "amount", "message": "value is not a valid integer"},
    {"field": "cvv", "message": "field required"}
  ]
}
```

`502`:

```json
{"detail": "No valid response from the acquiring bank"}
```

### `GET /payments/{id}`

#### Usage

Retrieve a payment

#### Design Details

1. If `id` exists in repository, return `200` with the payment (`PaymentResponse`, without the authorization code).
2. If `id` does not exist in the repository, return `404`.

#### Response

*Example:*

`200`:

```json
{
  "id": "66797cc1-d8f8-4275-b17e-37340b777e83",
  "status": "Authorized",
  "last_four_card_digits": "8877",
  "expiry_month": 4,
  "expiry_year": 2030,
  "currency": "GBP",
  "amount": 100
}
```

`404`:

```json
{"detail": "Payment not found"}
```

## Results with the bank simulator

The simulator decides the result from the last digit of the card number:

| Last digit | Simulator | Gateway |
| --- | --- | --- |
| 1, 3, 5, 7, 9 | `200`, authorized | `200 Authorized` |
| 2, 4, 6, 8 | `200`, not authorized | `200 Declined` |
| 0 | `503` | `502` |


## Notes

1. Bank failures return `502`, instead of `Declined`. Declined means the bank refused the payment.  When the bank gives no valid response, the result is uncertain.
2. The gateway would never store or log full card number or CVV, per  Payment Card Industry Data Security Standard (PCI DSS).
3. The amount assumes to be greater than 0.
4. The supported currencies has already been listed in config. So no need to check for length of currency string.
5. The card number, CVV, and last 4 digits are stored as string. Because these values could have leading zeros.
6. Declined payments are stored in the repository, like the authorized ones.
7. Validation uses Pydantic validators with strict types (`StrictStr`, `StrictInt`). By default, Pydantic v1 converts `"100"` to `100` and truncates `10.5` to `10`. Strict types reject these values, so the merchant's data is never silently changed.
8. Failed fields would be thrown from Pydantic error locations, whereas `body` would be thrown at JSON malformation.
9. In-memory storage is used, as the requirements allow. Payments are lost on restart and are not shared between worker processes.

## Testing

| File | What it tests | Bank |
|---|---|---|
| `test_models.py` | Every validation rule, with valid values and boundary values | None |
| `test_repository.py` | Save and get. The card number and CVV are never stored | None |
| `test_bank_client.py` | The request format, the response parsing, and every error path | Fake HTTP transport (`httpx.MockTransport`) |
| `test_api.py` | Both endpoints: Authorized, Declined, Rejected without a bank call, `502` with nothing stored and no card number in the log, `404` | Fake bank client, through `app.dependency_overrides` |
| `test_integration.py` | The full path against the real simulator: last digit odd, even and 0 | Bank simulator |
