import os

# Supported currencies that could be managed separately in configs
SUPPORTED_CURRENCIES = {"USD", "GBP", "EUR"}

BANK_URL = os.getenv("BANK_URL", "http://localhost:8080")
BANK_TIMEOUT_IN_SECONDS = 5.0
