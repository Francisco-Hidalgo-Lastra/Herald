# Design

This is the plan the code follows. Each decision gets an ADR in [adr/](adr/) when the phase that implements it lands.

## What the service does

Herald reads Gmail and Outlook mailboxes on a schedule and turns each email into a typed record: a receipt, a subscription renewal, a deadline, a shipment or a security alert. It stores the records in PostgreSQL and serves them through an HTTP API, together with a daily digest and suggestions for cleaning up the mailbox.

A user adds a mailbox through the API. Every 15 minutes a scheduled job downloads new mail over IMAP, and a language model extracts a record from each new email. The extracted facts are kept after the email bodies are deleted, so Herald builds a history: subscription spend per month, deadlines coming up, and senders whose mail is never opened.

## Safety rules

- Herald never changes a mailbox. It opens folders with IMAP `EXAMINE` and fetches with `BODY.PEEK`, so nothing is marked as read. There is no code that deletes, moves, flags or sends mail. An integration test records every message's flags before a sync and checks that none changed.
- Cleanup happens in a mail client. Herald only suggests rules, with the evidence behind each one, and a client such as Gatekeep applies them after asking the user.
- Unsubscribe links are returned to the client and never opened by Herald.
- Mailbox credentials are encrypted with a key per user, and that key is encrypted by Cloud KMS.
- Logs never contain email content or addresses.
- Email bodies are deleted 30 days after extraction. Removing a mailbox deletes everything Herald stored from it.

## Decisions

| Area | Decision |
|---|---|
| Stack | Python 3.13, FastAPI, async SQLAlchemy with asyncpg, Alembic, Pydantic, uv, ruff, mypy, pytest |
| Users | Many users. An admin creates users with `herald user create`. There is no sign-up or password flow |
| API auth | API keys, one per device. Shown once, stored as a SHA-256 hash with a visible prefix, revocable, with a last-used time. A demo user's keys can only read |
| Credential storage | Envelope encryption: a data key per user encrypts that user's mailbox credentials, and Cloud KMS encrypts the data key. A key from an environment variable stands in for KMS locally |
| Gmail access | IMAP with an App Password |
| Outlook access | IMAP with OAuth 2.0 device code flow through one Herald app registration. Refresh tokens are saved again after every refresh, because Microsoft rotates them |
| IMAP client | `imap-tools`, folders opened with `readonly=True`, fetches with `mark_seen=False` |
| Folders | Gmail: `[Gmail]/All Mail`. Outlook: every folder except Deleted Items, Junk and Outbox |
| Sync | Incremental by `UIDVALIDITY` and the last UID seen per folder. A changed `UIDVALIDITY` resyncs that folder. Messages are deduplicated by `Message-ID` |
| Backfill | 90 days, newest first, resumed each day until done. Progress is reported per account |
| Job queue | A Postgres table. Workers claim jobs with `SELECT ... FOR UPDATE SKIP LOCKED`. One queued or running sync per account, enforced by a partial unique index |
| Retries | Network errors retry 3 times with backoff. Authentication errors set the account to `needs_reauth` and stop retrying |
| Scheduling | Production: Cloud Scheduler starts Cloud Run Jobs that drain the queue and exit. Local: a worker loop and a scheduler process in Docker Compose |
| Extraction | One model call per email. The response must match a JSON schema built from a Pydantic union of every record type plus `none`. Invalid output gets one retry with the validation error, then the email is marked `extraction_failed` |
| Grounding | Every record carries `source_quote`, which must appear word for word in the email or the record is dropped |
| Record types | Receipts, subscriptions and deadlines first. Shipments and security alerts after |
| LLM provider | OpenRouter in production, Ollama locally. Both through the `openai` Python SDK and Chat Completions, with `json_schema`, `strict: true` and `provider.require_parameters: true` |
| LLM privacy | Every request sends `provider.zdr: true` and `provider.data_collection: "deny"`. The account opts out of training |
| Model choice | An eval runs about five candidate models from different vendors. Herald uses the cheapest model within 3 points of the best per-field accuracy. The next cheapest model that passes is the fallback |
| LLM cost limits | 500 model calls per user per day in Herald, and a $2 daily credit limit on the OpenRouter key |
| Cost tracking | Each extraction stores input tokens, output tokens, OpenRouter's `cost` and the model that answered |
| Eval | About 60 synthetic emails with labelled expected output. Type accuracy and per-field accuracy with normalisation. CI replays recorded responses. Live runs are manual and their results are committed to `docs/evals/` |
| Money | `Decimal` with an ISO 4217 currency code. Totals per currency, no conversion |
| Suggestions | Deterministic rules, no model. A sender is flagged at 20 or more emails in 90 days with fewer than 10% opened. `List-Unsubscribe` marks newsletters |
| Digest | Built from SQL queries at 07:00 in the user's timezone. Served only through the API |
| Retention | Bodies deleted 30 days after extraction. Headers and records kept |
| API | `/v1` prefix, cursor pagination, RFC 9457 problem details, 60 requests a minute per key (10 for demo keys) counted in Postgres, OpenAPI at `/docs` |
| Database | Neon serverless Postgres |
| GCP | Cloud Run for the API, Cloud Run Jobs and Cloud Scheduler for the workers, Cloud KMS, Secret Manager for the OpenRouter key, Artifact Registry, Cloud Logging and Cloud Monitoring |
| Alerts | A job that fails 3 times, and an account with no successful sync in 2 hours |
| Terraform | A `bootstrap` stack (state bucket, Artifact Registry, Workload Identity Federation) and a `main` stack that stays up |
| CI/CD | GitHub Actions: lint, mypy and tests on every pull request, images pushed to Artifact Registry on `main`, manual deploy job, Workload Identity Federation instead of stored keys |
| Tests | Unit tests for pure logic. Integration tests against real Postgres and GreenMail in Compose. Recorded model responses instead of live calls |
| Demo | A throwaway Gmail account filled once with synthetic emails by `scripts/seed_demo_mailbox.py`, which is not part of the service. The README publishes a read-only demo key |

## Data model

| Table | Holds |
|---|---|
| `users` | Name, timezone, demo flag |
| `api_keys` | User, name, prefix, SHA-256 hash, created, last used, revoked |
| `mail_accounts` | User, provider, address, status (`active`, `needs_reauth`), encrypted credential, encrypted data key, backfill progress, last successful sync |
| `folders` | Account, name, `UIDVALIDITY`, last UID seen |
| `messages` | Account, folder, UID, `Message-ID`, sender, subject, date, seen flag, `List-Unsubscribe`, body text until deleted, extraction status |
| `extractions` | One row per model call: message, model, prompt version, tokens, cost, outcome, error |
| `records` | Message, user, type, typed columns used in queries (amount, currency, due date, vendor), other fields as JSONB, `source_quote`, model, prompt version |
| `suggestions` | User, sender, kind, evidence as JSONB, unsubscribe link |
| `digests` | User, date, content as JSONB |
| `jobs` | Kind, account, payload, state (`queued`, `running`, `done`, `dead`), attempts, run after, lease expiry, last error |

## API

| Method and path | Purpose |
|---|---|
| `POST /v1/accounts/gmail` | Add a Gmail account with an App Password |
| `POST /v1/accounts/outlook` | Start the device code flow. Returns the code and the sign-in link |
| `GET /v1/accounts`, `GET /v1/accounts/{id}` | Status, last sync, backfill progress |
| `DELETE /v1/accounts/{id}` | Delete everything Herald stored for that account. The mailbox itself is untouched |
| `GET`, `POST`, `DELETE /v1/keys` | List, create and revoke API keys |
| `GET /v1/records` | Filter by type, date range, vendor |
| `GET /v1/messages/{message_id}/record` | The record for one email, looked up by `Message-ID` |
| `GET /v1/subscriptions` | Active subscriptions and monthly totals per currency |
| `GET /v1/suggestions` | Cleanup suggestions with their evidence |
| `GET /v1/digest/latest` | The most recent digest |
| `GET /healthz` | Liveness |

## Phases

1. Repository skeleton, Docker Compose (Postgres, GreenMail) and CI
2. Users, API keys, envelope encryption, and mailbox accounts with Gmail and Outlook sign-in
3. Incremental read-only IMAP sync and the flags-unchanged test
4. Postgres job queue, worker and scheduler
5. Extraction: schemas, the OpenAI-compatible client, the `source_quote` check, and the eval suite on recorded responses
6. Live eval runs across the candidate models, the model choice, and `docs/evals/`
7. Records API, digest, suggestions and the retention job
8. Terraform on GCP and Neon, Cloud Run and Cloud Scheduler, alerts, and the public demo key
9. README with an architecture diagram and eval results
10. Optional: a Herald panel in Gatekeep
