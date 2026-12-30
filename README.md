# Industrial Quality Intelligence Platform (IQIP)

AI-Powered Industrial Quality Inspection and Defect Detection Platform.

**Current status: Phase 8, accounts and security.** People log in, and their roles
decide what they may do. Inspectors can upload or photograph a part,
start an analysis of steel surfaces, see the evidence of every possible defect, record their own decision
and print a report with advisory guidance. The first trained model, `gc10-resnet50-1333` 1.0.0, works with the application. **It is an
experimental prototype and not ready for production:** on the test images it missed 47% of the known
defects. See its [results](ml/README.md#results-of-version-100). The weights are not in Git, so a new
copy starts in mock mode with invented, clearly labelled results.

IQIP is planned to cover steel surfaces, welds, metal castings and advanced radiographic inspection.

| Document | Content |
| --- | --- |
| [Architecture overview](docs/architecture/overview.md) | Structure, rules and roadmap |
| [API guide](docs/api.md) | Endpoints, limits and error codes |
| [Database guide](docs/database.md) | Setup, tables and migrations |
| [Decision 0001](docs/decisions/0001-foundation-tooling.md) | Tooling |
| [Decision 0002](docs/decisions/0002-inspection-storage.md) | Inspection data, image storage and security |
| [Decision 0003](docs/decisions/0003-inspection-interface.md) | Inspection interface |
| [Decision 0004](docs/decisions/0004-steel-defect-model.md) | Steel defect model |
| [Decision 0005](docs/decisions/0005-inference-and-review.md) | AI analysis and human review |
| [Decision 0006](docs/decisions/0006-camera-and-report.md) | Camera, report and advisory guidance |
| [Decision 0007](docs/decisions/0007-accounts-and-security.md) | Accounts, roles and audit log |
| [Accounts runbook](docs/runbooks/accounts-and-security.md) | Update to Phase 8, lost passwords, suspicious logins |
| [Inference service](inference/README.md) | Mock mode, settings, connecting the trained model |
| [Steel defect model](ml/README.md) | Dataset, training in Google Colab, evaluation, model package |

## Project structure

```text
backend/            FastAPI application, database migrations and tests
frontend/           React application and tests
inference/          Separate service that runs the model
ml/                 Steel defect model: data audit, training and evaluation
data/               Uploaded images and model packages, ignored by Git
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

### 3. Inference service

Needed only to analyse images. It has its own environment, because PyTorch is large:

```powershell
cd inference
py -3.13 -m venv .venv
.\.venv\Scripts\python.exe -m pip install --extra-index-url https://download.pytorch.org/whl/cpu "torch==2.14.0+cpu" "torchvision==0.29.0+cpu" -e ../ml -e ".[dev]"
Copy-Item .env.example .env
```

This starts in mock mode. See [how to connect the trained model](inference/README.md#connect-the-trained-model).

### 4. Configuration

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
| `IQIP_INFERENCE_URL` | No | Inference service on this computer, by default `http://127.0.0.1:8100` |
| `IQIP_INFERENCE_TIMEOUT_SECONDS` | No | Longest time for one image, by default 300 |
| `IQIP_CORS_ORIGINS` | No | Websites that may use the API, by default `["http://localhost:5173"]` |
| `IQIP_SESSION_IDLE_MINUTES` | No | Logout after this time without use, by default 60 |
| `IQIP_SESSION_HOURS` | No | Longest time until a new login, by default 12 |
| `IQIP_ENVIRONMENT` | No | `development`, `test` or `production` |
| `IQIP_LOG_LEVEL` | No | `DEBUG`, `INFO`, `WARNING`, `ERROR` or `CRITICAL` |
| `VITE_API_BASE_URL` | For production builds | Backend address used by the frontend |

Never commit `.env`. Restart both servers after changing it.

### 5. Database tables

Create or update the tables. The application never does this by itself:

```powershell
cd backend
.\.venv\Scripts\python.exe -m alembic upgrade head
```

**If you already have data, make a backup first** and follow the
[runbook](docs/runbooks/accounts-and-security.md#update-an-existing-installation-to-phase-8).

### 6. First administrator

There is no default account. Create yours, still in `backend`. The password stays invisible:

```powershell
.\.venv\Scripts\python.exe -m app.manage create-admin
```

## Run

PostgreSQL must be running. Use three terminals, all starting in the repository root.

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

Terminal 3, inference service:

```powershell
cd inference
.\.venv\Scripts\python.exe -m iqip_inference
```

Without it, everything except the AI analysis works.

| Address | Purpose |
| --- | --- |
| http://localhost:5173 | Web application |
| http://localhost:8000/health | Is the backend running? |
| http://localhost:8000/health/ready | Is the database reachable? |
| http://localhost:8000/health/inference | Is a model ready, and which one? |
| http://localhost:8000/docs | Interactive API documentation |

Press `Ctrl+C` in a terminal to stop its server.

**Never make the backend or PostgreSQL reachable from a network.** The login does not replace HTTPS and
the other parts of a real deployment, which are planned for Phase 11. Do not start it with
`--host 0.0.0.0`.

## Use the application

Open http://localhost:5173 and log in.

**Accounts and roles.** An administrator creates accounts under **Users** and hands over a temporary
password, which must be replaced at the first login. One person can have several roles:

| Role | Can |
| --- | --- |
| Inspector | Create inspections, start analyses, read results and reviews |
| Quality reviewer | Read inspections, start analyses, record decisions, create reports |
| Quality manager | Read inspections and reviews, create reports |
| Administrator | Manage accounts and read the audit log, but not see inspections |

You are logged out after 60 minutes without use, and after 12 hours at the latest. Change your password
by selecting your name. The **Audit log** records logins, uploads, analyses, reviews, reports and
changes of accounts.

**Dashboard.** Shows how many inspections are pending, processing, completed, failed or awaiting
review, the human decisions, the five newest inspections, and whether the backend, database and AI
service are ready. Select a value, such as
**Weld**, to open the matching list.

**Create an inspection.**

1. Select **New inspection**.
2. Choose the target, imaging method and inspection stage. A batch reference is optional.
3. Upload a JPEG or PNG image up to 20 MB, from 32 x 32 pixels up to 25 megapixels, or select **Take
   photo**. A preview appears, and you can replace or remove the image.
4. Select **Create inspection**. After the upload, the page of the new inspection opens.

Inspections cannot be changed or deleted. If the connection breaks during an upload, check the list
before you submit again, because the inspection may already have been saved.

**Take a photo.**

1. Select **Take photo** and allow the camera when the browser asks.
2. If there are several cameras, such as front and rear, choose one.
3. Select **Capture**, check the photo, then select **Use photo** or **Retake**.

- The camera runs only while its live picture is visible. It switches off after a capture, when you
  cancel or leave the page, and when the page is in the background.
- Nothing is sent before you confirm the photo and select **Create inspection**. The photo is then a
  JPEG file with the same limits, checks and analysis as an uploaded file.
- Browsers only offer the camera on https addresses and on localhost, so use the camera of the computer
  that runs IQIP. A phone cannot connect yet, because the application must stay on one computer.
- The model was trained on line-scan images. Its quality on camera photos is not known.

**Find an inspection.** Select **Inspections**, then filter by target, imaging method, stage,
status or human review. The batch reference search finds only complete, exact references. Select an inspection ID to
see all details and the original image.

**Analyse an image.** Open an inspection of a steel surface and select **Start analysis**. The page
updates by itself. Numbered boxes show possible defects, and every finding has a card with an enlarged
cut-out, its class, score and position. Select a finding to mark it on the image. The page also shows the exact model, its version and its SHA-256.

- Welds, castings and radiographic images are never sent to the model.
- Scores only sort the findings. They are not probabilities.
- No findings does not prove that the steel is free of defects.
- An orange note marks every result: invented for mock mode, meaningless for a smoke test, and
  experimental for a trained model. No model is approved for production.

**Review an inspection.** Accept, reject or flag each finding, choose the overall decision and select
**Save review**. It is saved under your account. Only a person decides about a part. Every review stays in the history.
Inspections without AI support can be reviewed too.

**Use the guidance.** For each detected class, a versioned rule set suggests what to examine next. It
always starts with "Hold for qualified human review" and never accepts, rejects or scraps a part. The
texts are preliminary and not a validated repair procedure. Punching holes and weld lines may be planned
features. The responsible qualified reviewer decides, may disagree, and that decision is stored
separately. Reviews from before Phase 8 have a typed name and are marked as not verified.

**Print a report.** Open an inspection, select **Report**, then **Print / Save as PDF**. For a file,
choose "Save as PDF" as the printer. The report separates AI findings, advisory guidance and human
decisions. The audit log records who
created and exported it. It is created from the stored data each time and is not saved, so keep the PDF file if you
need the exact document.

### How the frontend uses the API

The frontend reads the backend address from `VITE_API_BASE_URL` and calls only the endpoints in the
[API guide](docs/api.md):

| Screen | Requests |
| --- | --- |
| Every page | `/api/v1/auth/...` |
| Dashboard | `GET /health`, `GET /health/ready`, `GET /health/inference`, `GET /api/v1/inspections` |
| Inspections | `GET /api/v1/inspections` with filters, `limit` and `offset` |
| New inspection | `POST /api/v1/inspections` |
| Inspection page | `GET /api/v1/inspections/{id}`, `GET /api/v1/images/{id}/content`, `GET` and `POST .../analyses`, `GET` and `POST .../reviews`, `POST .../reports` |
| Users | `/api/v1/users` |
| Audit log | `GET /api/v1/audit-events` |

The backend must allow the address of the frontend in `IQIP_CORS_ORIGINS`.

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
npm run format:check
npm test
$env:VITE_API_BASE_URL = "http://localhost:8000"; npm run build
```

The production build needs `VITE_API_BASE_URL`, either set as above or in `.env`, and stops with an
error if it is missing or invalid. The address is stored in the built files, so use the real backend
address when building for deployment. `npm run dev` uses `http://localhost:8000` by default.

To fix formatting automatically, run `npm run format`.

Inference service, from `inference/`: the same five commands as for the backend. Machine learning code:
see the [training guide](ml/README.md).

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
- **No account or forgotten password:** see the [runbook](docs/runbooks/accounts-and-security.md).
- **The login page appears again and again:** open the application with `localhost`, not `127.0.0.1`,
  and allow cookies for it.
- **"Your account cannot open this page":** an administrator must give you another role.
- **`database_unavailable`:** check that the PostgreSQL service is running and that the password in
  `.env` is correct. In PowerShell as administrator: `Start-Service postgresql-x64-17`.
- **`internal_error` after an update:** apply new migrations with `alembic upgrade head`.
- **"AI service unavailable":** start the inference service (terminal 3).
- **"No AI model":** open http://127.0.0.1:8100/health, which explains the reason.
- **The camera does not start:** open the application with `localhost`, allow the camera in the settings of
  the browser for this page, and close other programs that use it. Uploading a file always works.
- **An analysis stays "Processing" after a crash:** wait six minutes, then select **Start again**.
- **Port 5173 or 8000 is in use:** stop the other program, or use other ports. The frontend does not
  switch ports by itself, because the backend only accepts requests from the configured address.
  For example, start the backend with
  `$env:IQIP_CORS_ORIGINS = '["http://localhost:5174"]'` and `--port 8001`, and the frontend with
  `$env:VITE_API_BASE_URL = "http://localhost:8001"; npm run dev -- --port 5174`.
- **`VITE_API_BASE_URL` is missing or not valid:** set the full backend address, for example
  `https://api.example.com`, and build again.
- **Startup fails with a `CORS origin` error:** write origins in `.env` without a path or trailing
  slash, for example `http://localhost:5173`.
- **`test_constraints` fails:** run the backend install command from Setup again.
- **Python version error during installation:** recreate `.venv` with `py -3.13`.
