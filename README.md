# Industrial Quality Intelligence Platform (IQIP)

AI-Powered Industrial Quality Inspection and Defect Detection Platform.

**Current status: Phase 3, inspection backend.** The backend stores inspections and their images.
The screens for inspections, login and AI models are not implemented yet.

IQIP is planned to cover steel surfaces, welds, metal castings and advanced radiographic inspection.

| Document | Content |
| --- | --- |
| [Architecture overview](docs/architecture/overview.md) | Structure, rules and roadmap |
| [API guide](docs/api.md) | Endpoints, limits and error codes |
| [Database guide](docs/database.md) | Setup, tables and migrations |
| [Decision 0001](docs/decisions/0001-foundation-tooling.md) | Tooling |
| [Decision 0002](docs/decisions/0002-inspection-storage.md) | Inspection data, image storage and security |

## Project structure

```text
backend/            FastAPI application, database migrations and tests
frontend/           React application and tests
data/               Uploaded images, created when needed and ignored by Git
docs/               Guides, architecture and decision records
.github/workflows/  Automated checks (CI)
.env.example        Configuration template
```

## Requirements

- Git
- Python 3.13
- Node.js 22.13 or newer in the 22 series, or 24 and newer
- PostgreSQL 17, running on the same computer

Docker is not needed in this phase.

## Setup

The commands use Windows PowerShell and start in the repository root.

### 1. Backend

```powershell
cd backend
py -3.13 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -c constraints.txt -e ".[dev]"
```

`constraints.txt` holds the exact version of every dependency, so all machines and CI match.

On macOS or Linux, use `python3.13 -m venv .venv` and replace `.\.venv\Scripts\python.exe` with
`.venv/bin/python` in every command.

### 2. Frontend

```powershell
cd frontend
npm ci
```

### 3. Configuration

Create the database role and both databases once, as described in the
[database guide](docs/database.md). Then run this in the repository root:

```powershell
Copy-Item .env.example .env
```

Open `.env` in an editor and replace `CHANGE_ME` with the `iqip_app` password in both places.
Special characters in it must be URL-encoded, for example `%40` for `@` and `%25` for `%`.

| Variable | Required | Purpose |
| --- | --- | --- |
| `IQIP_DATABASE_URL` | Yes | Development database. Must be on this computer and must not use `postgres`. |
| `IQIP_TEST_DATABASE_URL` | For tests | Test database, **erased by the tests**. Its name must end in `_test`. |
| `IQIP_IMAGE_STORAGE_DIR` | No | Image folder, by default `data/images` |
| `IQIP_CORS_ORIGINS` | No | Websites that may use the API, by default `["http://localhost:5173"]` |
| `IQIP_ENVIRONMENT` | No | `development`, `test` or `production` |
| `IQIP_LOG_LEVEL` | No | `DEBUG`, `INFO`, `WARNING`, `ERROR` or `CRITICAL` |
| `VITE_API_BASE_URL` | For production builds | Backend address used by the frontend |

Never commit `.env`. Restart both servers after changing it.

### 4. Database tables

Create or update the tables. The application never does this by itself:

```powershell
cd backend
.\.venv\Scripts\python.exe -m alembic upgrade head
```

## Run

PostgreSQL must be running. Use two terminals, both starting in the repository root.

Terminal 1, backend:

```powershell
cd backend
.\.venv\Scripts\python.exe -m uvicorn app.main:create_app --factory --reload
```

Terminal 2, frontend:

```powershell
cd frontend
npm run dev
```

| Address | Purpose |
| --- | --- |
| http://localhost:5173 | Web application |
| http://localhost:8000/health | Is the backend running? |
| http://localhost:8000/health/ready | Is the database reachable? |
| http://localhost:8000/docs | Interactive API documentation |

Press `Ctrl+C` in a terminal to stop its server.

**There is no login yet, so never make the backend reachable from a network.** Do not start it with
`--host 0.0.0.0`.

## Checks

CI runs these same checks on every pull request and on every push to `main`.

Backend, from `backend/`:

```powershell
.\.venv\Scripts\python.exe -m pip check
.\.venv\Scripts\python.exe -m ruff check .
.\.venv\Scripts\python.exe -m ruff format --check .
.\.venv\Scripts\python.exe -m mypy
.\.venv\Scripts\python.exe -m pytest
```

The database tests use and **erase** the database in `IQIP_TEST_DATABASE_URL`. Without that variable
they are skipped, except in CI, where they fail.

To fix formatting automatically, run `.\.venv\Scripts\python.exe -m ruff format .`

Frontend, from `frontend/`:

```powershell
npm run lint
npm test
$env:VITE_API_BASE_URL = "http://localhost:8000"; npm run build
```

The production build needs `VITE_API_BASE_URL`, either set as above or in `.env`, and stops with an
error if it is missing or invalid. The address is stored in the built files, so use the real backend
address when building for deployment. `npm run dev` uses `http://localhost:8000` by default.

## Update backend dependencies

1. Change the version in `backend/pyproject.toml`.
2. From `backend/`, install without the constraints and save the new versions. Do this on Windows,
   because `colorama` and `tzdata` are only installed there.

   ```powershell
   .\.venv\Scripts\python.exe -m pip install --upgrade --upgrade-strategy eager -e ".[dev]"
   .\.venv\Scripts\python.exe -m pip freeze --exclude-editable | Out-File -Encoding ascii constraints.txt
   ```

3. Run all backend checks and review the changes to both files before committing.

## Troubleshooting

- **"Backend unavailable" in the browser:** start the backend, then select **Try again**.
- **`database_url` field required:** create `.env` as described in Setup.
- **`database_unavailable`:** check that the PostgreSQL service is running and that the password in
  `.env` is correct. In PowerShell as administrator: `Start-Service postgresql-x64-17`.
- **`internal_error` after an update:** apply new migrations with `alembic upgrade head`.
- **Port 5173 is in use:** stop the other program. The frontend does not switch ports, because the
  backend only accepts requests from the configured address.
- **`VITE_API_BASE_URL` is missing or not valid:** set the full backend address, for example
  `https://api.example.com`, and build again.
- **Startup fails with a `CORS origin` error:** write origins in `.env` without a path or trailing
  slash, for example `http://localhost:5173`.
- **`test_constraints` fails:** run the backend install command from Setup again.
- **Python version error during installation:** recreate `.venv` with `py -3.13`.
