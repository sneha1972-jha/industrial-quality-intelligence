# Architecture overview

## Current state (Phase 2)

```text
Browser: React + TypeScript  ──HTTP/JSON──►  Backend API: FastAPI
```

- The frontend asks the backend for `GET /health` and shows whether it is reachable.
- There is no database, authentication, image upload or AI model yet.
- Without authentication, the platform must only run on a developer's own machine.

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
| 4 | Steel defect model: dataset checks, training and evaluation |
| 5 | Inference service and backend integration |
| 6 | Inspector interface: upload, defect overlay, history and review |
| 7 | Hardening: login, roles, audit trail, Docker and monitoring |
| 8 | Weld and casting models |
| 9 | Advanced radiographic inspection |
