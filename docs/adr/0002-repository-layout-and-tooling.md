# 2. Repository layout and tooling

Status: accepted

## Context

The API and the worker share database models, settings and clients. They deploy separately, the API as a Cloud Run service and the worker as Cloud Run Jobs, but change together.

## Decision

One repository and one Python package, `herald`, with subpackages:

- `api`: FastAPI routes and request handling
- `worker`: job handlers for sync, extraction, digests and retention (added in phase 4)
- `core`: settings, models and clients that both use

Terraform lives in `infra/` in the same repository.

Tooling:

- uv manages Python versions, dependencies and the lockfile (`uv.lock`).
- ruff lints and formats.
- mypy checks types in strict mode.
- pytest runs the tests. Tests that need the Compose services carry the `integration` marker.

Work happens on branches and merges into `main` through pull requests. `main` is protected and requires CI to pass. Commit messages follow Conventional Commits (`feat:`, `fix:`, `chore:`).

## Reasons

- A change to a model and the code that uses it land in one pull request, so the API and the worker never disagree about the schema.
- uv installs from the lockfile in seconds, which keeps CI and Docker builds fast and repeatable.
- The `integration` marker lets `pytest -m "not integration"` run the fast tests without Docker.

## Alternatives

- One repository per service would add a shared library to version and publish, for two deployables owned by one person.
- Poetry does the same job as uv but resolves and installs more slowly.

## Consequences

- The API and worker images are built from the same Dockerfile and differ only in their start command.
