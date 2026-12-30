# ShiftSync

ShiftSync helps store managers plan weekly shifts around employees' class schedules.
Employees can submit their availability through a link shared on Zalo without
creating an account. Managers can lock shift assignments, see which shifts
are understaffed, and share the final schedule.

## Tech stack

| Component | Technologies |
| --- | --- |
| Web | Next.js, TypeScript, Node.js 24, pnpm |
| API | Python 3.12, FastAPI, SQLAlchemy, Alembic, PostgreSQL 17 |
| Scheduling | Redis 7, RQ, Google OR-Tools CP-SAT |
| Deployment and testing | Docker Compose, GitHub Actions, Ruff, pytest, ESLint, Gitleaks |

## Quick start with Docker Compose

Install Docker with Compose v2. Open PowerShell in the repository root.
If you don't already have a `.env` file, create one from the
[example configuration](.env.example).

```powershell
if (-not (Test-Path -LiteralPath .env)) {
    Copy-Item -LiteralPath .env.example -Destination .env
}
```

In the new `.env` file, set `POSTGRES_PASSWORD` and `SECRET_KEY` to two
different random hexadecimal strings, each 64 characters long. Keep the
default URLs. You can leave the Telegram settings blank.

```powershell
docker compose config --quiet
docker compose up -d --build --wait
docker compose exec api alembic upgrade head
```

Open [ShiftSync](http://127.0.0.1:3000/login) to create an account and set up a store.
Explore the API in [Swagger UI](http://127.0.0.1:8000/docs) or
[check the API's health](http://127.0.0.1:8000/health).

Run `docker compose down` to stop the services and keep your data.
Before upgrading, back up PostgreSQL with `pg_dump`. To roll back, rebuild
the services from a stable commit. If the database schema is incompatible
with that version, restore the backup.

## Lint, test, and build

Run these commands from the repository root with Python 3.12, uv, Node.js 24,
and pnpm 11.25.0. They match the backend and frontend checks in the
[CI workflow](.github/workflows/ci.yml).

```powershell
Push-Location backend
uv sync --frozen
uv run --frozen ruff check .
uv run --frozen pytest -q
Pop-Location

Push-Location frontend
pnpm install --frozen-lockfile
pnpm lint
pnpm build
Pop-Location
```

To run all integration tests, set `TEST_DATABASE_URL` to point to a dedicated
PostgreSQL 17 test database with all migrations applied. Set `TEST_REDIS_URL`
to point to a dedicated Redis 7 test instance. Set both variables before
running pytest. If either variable is missing, pytest skips the tests that
require the corresponding service.

## Documentation

- [AGENTS.md](AGENTS.md) provides instructions for AI agents working in this repository.
- The [ShiftSync specification](docs/SRS_ShiftSync.md) covers requirements, architecture, the data model, and acceptance criteria.
