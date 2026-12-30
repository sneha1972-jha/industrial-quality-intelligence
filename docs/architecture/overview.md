# Architecture overview

## Current state (Phase 8)

```text
Browser: React ──HTTP/JSON──► Backend API: FastAPI ──► PostgreSQL (inspections, results, reviews,
                                   │          │        accounts, sessions, audit log)
                                   │          └──────► data/images/ (original files)
                                   ▼ image bytes, only on this computer
                              Inference service ──► model package (files, not in Git)
```

- The backend stores inspections, original images, AI results and human reviews. See the
  [API guide](../api.md) and the [database guide](../database.md).
- The [inference service](../../inference/README.md) uses the prediction code of the
  [`ml/` folder](../../ml/README.md). It knows neither the database nor the frontend.
- The trained model `gc10-resnet50-1333` 1.0.0 is connected through local settings. It is
  **experimental**, and every result says so. Mock results are labelled in every part of the system.

An analysis runs in these steps:

1. A person starts it. The backend locks the inspection, checks that it is a visual image of a steel
   surface, saves a `running` analysis and answers at once.
2. A background worker compares the image file with its checksum and sends it to the service.
3. The backend checks the answer against the output contract, then saves the result and the exact
   model in one step. Every failure is saved with a reason.
4. A person reviews the findings and decides about the part. The AI never does.

Every request passes these checks in the backend:

1. The `Host` and `Origin` headers must be allowed, and a session cookie must exist.
2. The session must be valid, and the account active. Roles are read again for each request.
3. The endpoint names one permission, which one of the roles must include.
4. Important actions write an entry to the audit log in the same transaction.

See [decision 0007](../decisions/0007-accounts-and-security.md). HTTPS and a deployment do not exist yet,
so the platform must still run on one computer only.

### Backend structure

| Folder in `backend/app/` | Responsibility |
| --- | --- |
| `api/` | Addresses, inputs and outputs |
| `schemas/` | Format of requests and responses |
| `services/` | Rules: image checks, inspections, analyses, reviews, reports, accounts and audit log |
| `integrations/` | Image files and the inference service |
| `db/` | Tables, connections and sessions |
| `core/` | Settings, logging, errors, request checks, permissions and password hashing |
| `manage.py` | Commands for the first administrator and lost passwords |

### Frontend structure

| Folder in `frontend/src/` | Responsibility |
| --- | --- |
| `api/` | Requests, response types and checks, error messages |
| `pages/` | One component per address, listed in `routes.tsx` |
| `features/auth/` | Login, own password, and which parts a person may see |
| `features/users/`, `features/audit/` | Account management and audit log |
| `features/inspections/` | List, filters, pagination, details, cache keys |
| `features/create-inspection/` | Form, image checks and upload |
| `features/analysis/` | Analysis status, boxes on the image, finding details |
| `features/review/` | Review form and history |
| `features/dashboard/` | Totals, breakdowns and recent inspections |
| `features/health/` | Backend, database and AI service status |
| `components/`, `hooks/` | Parts shared by several features |

A feature may use `api/`, `components/`, `hooks/`, `auth/`, the shared parts of `inspections/`, and `review/` may use
the labels of `analysis/`.

## Approved target

```text
Browser ──► Backend API ──► PostgreSQL (metadata, results, reviews)
                 │     └──► Image storage (local disk, later S3-compatible)
                 ▼
          Inference service (PyTorch + OpenCV)
                 ▲
          Model files produced by offline training
```

Rules that keep the parts independent:

1. The frontend talks only to the backend.
2. Only the backend accesses PostgreSQL and image storage.
3. The inference service reports defects. A person decides pass or fail.
4. Image files are never stored inside PostgreSQL.
5. If no model is available, the inspection fails with a clear reason. Results are never invented.

## Camera, guidance and report

These parts are mostly in the frontend and use the documented API:

| Part | Task |
| --- | --- |
| `features/camera/` | Takes one photo and hands it over as a file. The upload does not know the difference. |
| `features/guidance/` | Versioned advisory texts for each defect class. No connection to the model or to reviews. |
| `features/report/` | Shows the report of the backend and guidance as a printable document. The backend records its creation and export. |

The report keeps three sources apart: the AI model, the rule set and people. See
[decision 0006](../decisions/0006-camera-and-report.md).

## Roadmap

| Phase | Scope |
| --- | --- |
| 2 | Foundation: backend, frontend, tests and CI |
| 3 | Inspection backend: database, uploads and image storage |
| 4 | Inspection interface: dashboard, list, creation and detail pages |
| 5 | Steel defect model: dataset checks, training and evaluation. **First version is a prototype** |
| 6 | Inference service, backend integration, defect overlay and review |
| 7 | Camera, evidence of every finding, advisory guidance and printable report |
| 8 | Authentication and security: login, roles, account management and audit log |
| 9 | Batches and production traceability, several images per inspection |
| 10 | Quality analytics |
| 11 | Cloud and enterprise deployment, with HTTPS and monitoring |
| 12 | Advanced AI: calibration, reviewed training data, model registry, further materials and methods |

Each phase starts only after the one before it was reviewed and merged.
