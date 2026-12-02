# Herald

A backend service that reads Gmail and Outlook mailboxes read-only and turns each email into a typed record: a receipt, a subscription renewal, a deadline. It stores the records in PostgreSQL and serves them through an HTTP API, with a daily digest and suggestions for cleaning up the mailbox. Herald never deletes, moves, flags or sends mail.

Work in progress. See [docs/design.md](docs/design.md) for the planned architecture.

## Run locally

You need [uv](https://docs.astral.sh/uv/) and Docker.

```sh
uv sync
docker compose up -d postgres greenmail
uv run pytest
```

`uv run pytest -m "not integration"` runs only the tests that need no containers.

To run the API in Docker as well:

```sh
docker compose up --build
curl localhost:8000/healthz
```

The OpenAPI page is at <http://localhost:8000/docs>.

## Local services

| Service | Stands in for | Port |
|---|---|---|
| Postgres 18.7 | Neon | 5432 |
| GreenMail 2.1.15 | Gmail and Outlook IMAP | 3143 (IMAP), 3993 (IMAPS), 3025 (SMTP) |

GreenMail starts with one mailbox, `demo@herald.test`, password `demo-password`.
