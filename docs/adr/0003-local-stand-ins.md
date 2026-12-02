# 3. Local stand-ins for Neon and the mail servers

Status: accepted

## Context

Development and integration tests need Postgres and an IMAP server without a cloud account, a real mailbox or network access. The code should use the same drivers and protocols as in production.

## Decision

Docker Compose runs:

| Production | Local stand-in | Port |
|---|---|---|
| Neon (Postgres) | `postgres:18.7` | 5432 |
| Gmail and Outlook IMAP | `greenmail/standalone:2.1.15` | 3143 IMAP, 3993 IMAPS, 3025 SMTP |

GreenMail starts with one user, `demo@herald.test`, whose login is the full address, as with Gmail and Outlook.

CI starts the same containers with `docker compose up -d postgres greenmail` before running the tests, so the integration tests run there too.

## Reasons

- Neon runs standard Postgres, so a local Postgres container needs no emulation. The version will be matched to Neon's when the Neon project is created in phase 8.
- GreenMail is a real IMAP server built for tests. Herald's read-only guarantee depends on IMAP behaviour (`EXAMINE`, `BODY.PEEK`, flags), which only a real server can check.
- Using the Compose file in CI means local runs and CI runs test against the same versions.

## Alternatives

- Mocking the IMAP client would test that Herald calls the mock as expected, not that the server leaves flags unchanged.
- Dovecot is a production IMAP server and could run in a container, but it needs more configuration to create test users and has no test-oriented features.
- A real throwaway Gmail account for tests would need network access and credentials in CI, and tests would interfere with each other.

## Consequences

- GreenMail may differ from Gmail and Outlook in edge cases: Gmail's labels as folders, Outlook's folder names, provider-specific errors. The demo account on real Gmail is the final check.
- Integration tests wait for GreenMail to accept connections, for up to 30 seconds, because it starts more slowly than Postgres.
