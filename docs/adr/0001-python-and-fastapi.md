# 1. Python and FastAPI

Status: accepted

## Context

Herald needs an HTTP API, workers that talk to IMAP servers and a language model provider, and a database. The language should have strong demand in backend job listings and good libraries for IMAP, JSON schema validation and model APIs.

## Decision

Python 3.13 with FastAPI. The data layer is SQLAlchemy 2.0 in async mode with the asyncpg driver, and Alembic manages migrations. Pydantic validates requests, settings and model output.

## Reasons

- Pydantic does three jobs here with one set of type definitions: API request validation, settings, and the JSON schema that model responses must match.
- FastAPI builds the OpenAPI schema and the `/docs` page from type hints, so the API documentation can't drift from the code. The public demo depends on that page.
- The API spends its time waiting on Postgres. Async handlers let one process serve other requests during that wait.
- The model provider SDKs and IMAP libraries are most mature in Python.

## Alternatives

- Go or Java would work for the API, but structured model output and IMAP handling have less library support there.
- Django with Django REST Framework is common in job listings. It brings an ORM and admin site Herald doesn't need, and FastAPI's type-driven validation fits the schema work better.

## Consequences

- mypy runs in strict mode to recover some of the safety a compiled language gives.
- Slow work (IMAP, model calls) never runs inside an API request. It goes to the worker.
