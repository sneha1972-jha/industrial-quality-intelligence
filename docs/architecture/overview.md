# Architecture overview

## Current state (Phase 6)

```text
Browser: React ──HTTP/JSON──► Backend API: FastAPI ──► PostgreSQL (inspections, results, reviews)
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

- Without authentication, the platform must only run on a developer's own machine.

### Backend structure

| Folder in `backend/app/` | Responsibility |
| --- | --- |
| `api/` | Addresses, inputs and outputs |
| `schemas/` | Format of requests and responses |
| `services/` | Rules: image checks, inspections, analyses and reviews |
| `integrations/` | Image files and the inference service |
| `db/` | Tables, connections and sessions |
| `core/` | Settings, logging, errors and request checks |

### Frontend structure

| Folder in `frontend/src/` | Responsibility |
| --- | --- |
| `api/` | Requests, response types and checks, error messages |
| `pages/` | One component per address, listed in `routes.tsx` |
| `features/inspections/` | List, filters, pagination, details, cache keys |
| `features/create-inspection/` | Form, image checks and upload |
| `features/analysis/` | Analysis status, boxes on the image, finding details |
| `features/review/` | Review form and history |
| `features/dashboard/` | Totals, breakdowns and recent inspections |
| `features/health/` | Backend, database and AI service status |
| `components/`, `hooks/` | Parts shared by several features |

A feature may use `api/`, `components/`, `hooks/` the shared parts of `inspections/`, and `review/` may use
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

These parts exist only in the frontend and use the documented API:

| Part | Task |
| --- | --- |
| `features/camera/` | Takes one photo and hands it over as a file. The upload does not know the difference. |
| `features/guidance/` | Versioned advisory texts for each defect class. No connection to the model or to reviews. |
| `features/report/` | Shows stored data and guidance as a printable document. Changes nothing. |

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
| 8 | Hardening: login, roles, audit trail, Docker and monitoring |
| 9 | Weld and casting models |
| 10 | Advanced radiographic inspection |
