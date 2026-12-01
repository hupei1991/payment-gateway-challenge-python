# Payment Gateway

It is a payment API gateway based on FastAPI. A merchant uses it to:

1. Process a card payment through the acquiring bank
2. Retrieve previous payments

The acquiring bank is the Mountebank simulator in `imposters`.

Details like design, API schema, and decisions would be put in  [DOCUMENTATION.md](DOCUMENTATION.md).

## Prerequisites

- Python 3.8 (see `.python-version`)
- [Poetry](https://python-poetry.org/)
- Docker with Docker Compose, for the bank simulator

## Getting started

```bash
make install            # install the dependencies from poetry.lock
docker-compose up -d    # start the bank simulator on localhost:8080
make run                # start the gateway on http://localhost:8000
make test               # run all tests
```

## Environment Variable

The gateway calls the bank at the URL `BANK_URL`.

`BANK_URL`: `http://localhost:8080`

## Project structure

```bash
├── .editorconfig           editor linting definitions
├── .env.example            environment variables
├── .python-version         Python version for pyenv
├── Makefile                makefile
├── docker-compose.yml      docker file for starting bank simulator
├── pyproject.toml          project's python dependencies
├── poetry.lock             locked dependency file
├── main.py                 program entry to start ASGI service
├── DOCUMENTATION.md        API, design, and key decisions
├── imposters/              bank simulator (unchanged from the template)
├── payment_gateway_api/
│   ├── app.py              API routes and logics
│   ├── models.py           Models definitions
│   ├── bank_client.py      Bank client based on httpx.Client
│   ├── repository.py       in-memory storage, in place of a database
│   └── configs.py          configurations
└── tests/
    ├── test_models.py
    ├── test_repository.py
    ├── test_bank_client.py
    ├── test_api.py
    ├── test_integration.py Integration tests
    └── test_example.py
```
