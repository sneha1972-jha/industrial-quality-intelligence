# 0002: Inspection data and image storage

- Status: accepted
- Date: 2026-12-27

## Context

Phase 3 stores inspections and their images reliably, before any AI exists. The images are quality
evidence, so they must stay unchanged and must not be lost.

## Decisions

| Decision | Reason |
| --- | --- |
| Separate `target` and `imaging_method` | Radiography is a way to make an image, not a material. A weld can be photographed or X-rayed. |
| Text columns with `CHECK` constraints | Adding a value needs only a simple migration, unlike a PostgreSQL enum type. |
| Several images per inspection in the database, one in the API | Several views can be added later without changing the tables. |
| Synchronous SQLAlchemy | Easier to read and debug. FastAPI runs these endpoints in worker threads. |
| Migrations only as an explicit command | Starting the application never changes the tables unexpectedly. |
| Image files outside PostgreSQL, original bytes unchanged | Keeps the database small and the evidence intact. |
| Store the file first, then the record | A failure can leave an unused file, but never a record without its image. |
| FastAPI's own limit for request size | It counts the upload while it arrives, so no custom code is needed for that. |
| Pillow to check images | Much smaller than OpenCV. The backend contains no AI libraries. |
| Tests on real PostgreSQL | SQLite behaves differently, for example with constraints. |
| Mypy | Finds type errors in database and API code before it runs. |

## Security without a login

*Since Phase 8, [decision 0007](0007-accounts-and-security.md) adds accounts. The rules below still apply.*

There is no login until Phase 8, so everything stays on one computer:

- The settings accept only a PostgreSQL server on this computer, and never the `postgres` role.
- Requests are refused unless they use a local host name. This stops hostile websites that point
  their own domain name at this computer.
- Uploads from websites outside `IQIP_CORS_ORIGINS` are refused, because CORS alone would not stop
  them from being sent.
- Inspections cannot be changed or deleted through the API.

These checks cannot see whether Uvicorn was started with `--host 0.0.0.0`. **Never use that option.**

## Consequences

- The backend now needs PostgreSQL and a `.env` file.
- `iqip_app` owns the tables, because it runs the migrations. Before deployment, use one role for
  migrations and another with fewer rights for the application.
- Unused image files are not removed automatically.
- Damage inside JPEG pixel data is not always detectable, because the format has no checksums.
