# Architecture overview

## Current state (Phase 5)

```text
Browser: React + TypeScript  ──HTTP/JSON──►  Backend API: FastAPI ──► PostgreSQL (metadata)
                                                                 └──► data/images/ (files)
```

- The backend stores inspections and their original images. See the [API guide](../api.md) and the
  [database guide](../database.md).
- The frontend shows a dashboard, the inspection list, a creation form and a page per inspection.
  It uses only the documented API and shows no number that the backend did not count.
- Every inspection stays `pending`, and no result is ever invented.
- The [`ml/` folder](../../ml/README.md) contains the training pipeline for the steel defect model. It
  is separate: the backend and frontend do not use it. The model has not been trained yet.
- Without authentication, the platform must only run on a developer's own machine.

### Backend structure

| Folder in `backend/app/` | Responsibility |
| --- | --- |
| `api/` | Addresses, inputs and outputs |
| `schemas/` | Format of requests and responses |
| `services/` | Rules: image checks, creating and finding inspections |
| `integrations/` | Image files |
| `db/` | Tables, connections and sessions |
| `core/` | Settings, logging, errors and request checks |

### Frontend structure

| Folder in `frontend/src/` | Responsibility |
| --- | --- |
| `api/` | Requests, response types and checks, error messages |
| `pages/` | One component per address, listed in `routes.tsx` |
| `features/inspections/` | List, filters, pagination, details, cache keys |
| `features/create-inspection/` | Form, image checks and upload |
| `features/dashboard/` | Totals, breakdowns and recent inspections |
| `features/health/` | Backend and database status |
| `components/`, `hooks/` | Parts shared by several features |

A feature may use `api/`, `components/`, `hooks/` and the labels and queries of `inspections/`.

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
3. The inference service reports defects. The backend decides pass or fail.
4. Image files are never stored inside PostgreSQL.
5. If no model is available, the inspection fails with a clear reason. Results are never invented.

## Roadmap

| Phase | Scope |
| --- | --- |
| 2 | Foundation: backend, frontend, tests and CI |
| 3 | Inspection backend: database, uploads and image storage |
| 4 | Inspection interface: dashboard, list, creation and detail pages |
| 5 | Steel defect model: dataset checks, training and evaluation. **Pipeline done, GPU training open** |
| 6 | Inference service, backend integration, defect overlay and review |
| 7 | Hardening: login, roles, audit trail, Docker and monitoring |
| 8 | Weld and casting models |
| 9 | Advanced radiographic inspection |
