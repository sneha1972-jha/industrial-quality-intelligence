# Industrial Quality Intelligence Platform (IQIP)

AI-Powered Industrial Quality Inspection and Defect Detection Platform.

**Current status: Phase 2, foundation.** The backend and frontend run and communicate through a
health check. Inspection features, the database, login and AI models are not implemented yet.

IQIP is planned to cover steel surfaces, welds, metal castings and advanced radiographic inspection.
See the [architecture overview](docs/architecture/overview.md) and
[tooling decisions](docs/decisions/0001-foundation-tooling.md).

## Project structure

```text
backend/            FastAPI application and tests
frontend/           React application and tests
docs/               Architecture and decision records
.github/workflows/  Automated checks (CI)
.env.example        Configuration template
```

## Requirements

- Git
- Python 3.13
- Node.js 22.13 or newer in the 22 series, or 24 and newer

Docker and PostgreSQL are not needed in this phase.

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

### 3. Configuration (optional)

The defaults work for local development. To change them, run this in the repository root:

```powershell
Copy-Item .env.example .env
```

Never commit `.env`. Restart both servers after changing it.

## Run

Use two terminals, both starting in the repository root.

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
| http://localhost:8000/health | Backend health check |
| http://localhost:8000/docs | Interactive API documentation |

Press `Ctrl+C` in a terminal to stop its server.

## Checks

CI runs these same checks on every pull request and on every push to `main`.

Backend, from `backend/`:

```powershell
.\.venv\Scripts\python.exe -m pip check
.\.venv\Scripts\python.exe -m ruff check .
.\.venv\Scripts\python.exe -m ruff format --check .
.\.venv\Scripts\python.exe -m pytest
```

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
   because `colorama` is only installed there.

   ```powershell
   .\.venv\Scripts\python.exe -m pip install --upgrade --upgrade-strategy eager -e ".[dev]"
   .\.venv\Scripts\python.exe -m pip freeze --exclude-editable | Out-File -Encoding ascii constraints.txt
   ```

3. Run all backend checks and review the changes to both files before committing.

## Troubleshooting

- **"Backend unavailable" in the browser:** start the backend, then select **Try again**.
- **Port 5173 is in use:** stop the other program. The frontend does not switch ports, because the
  backend only accepts requests from the configured address.
- **`VITE_API_BASE_URL` is missing or not valid:** set the full backend address, for example
  `https://api.example.com`, and build again.
- **Startup fails with a `CORS origin` error:** write origins in `.env` without a path or trailing
  slash, for example `http://localhost:5173`.
- **`test_constraints` fails:** run the backend install command from Setup again.
- **Python version error during installation:** recreate `.venv` with `py -3.13`.
