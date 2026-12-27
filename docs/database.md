# Database guide

IQIP uses PostgreSQL 17 on the developer's own computer.

| Database | Purpose |
| --- | --- |
| `iqip` | Development data |
| `iqip_test` | Automated tests only. **Tests erase it.** |

Both belong to the administrator `postgres`. The application, the migrations and the tests use the
role `iqip_app`, which can create tables but cannot create or drop databases or roles.

## Create the role and databases (once)

Open an administrator session and enter the `postgres` password:

```powershell
psql -h localhost -U postgres -d postgres
```

Run this in the session. `\password` asks for a new password without showing it.

```sql
CREATE ROLE iqip_app LOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE NOREPLICATION NOBYPASSRLS;
\password iqip_app
CREATE DATABASE iqip TEMPLATE template0 ENCODING 'UTF8';
CREATE DATABASE iqip_test TEMPLATE template0 ENCODING 'UTF8';
REVOKE ALL ON DATABASE iqip, iqip_test FROM PUBLIC;
GRANT CONNECT ON DATABASE iqip, iqip_test TO iqip_app;
\connect iqip
GRANT USAGE, CREATE ON SCHEMA public TO iqip_app;
\connect iqip_test
GRANT USAGE, CREATE ON SCHEMA public TO iqip_app;
\quit
```

Then set both database addresses in `.env`, as described in the [README](../README.md#3-configuration).

## Tables

```text
inspections 1 ───< images
```

| `inspections` | Meaning |
| --- | --- |
| `id` | UUID |
| `target` | `steel_surface`, `weld` or `casting` |
| `imaging_method` | `visual` or `radiographic` |
| `stage` | `incoming`, `in_process` or `final` |
| `batch_reference` | Optional, up to 100 characters |
| `status` | `pending`, `processing`, `completed` or `failed`. Only `pending` is used so far. |
| `created_at`, `updated_at` | Time with time zone, returned in UTC |

| `images` | Meaning |
| --- | --- |
| `id` | UUID |
| `inspection_id` | The inspection. It cannot be deleted while it has images. |
| `storage_key` | Location inside the image folder. Internal, never returned by the API. |
| `original_filename` | For display only |
| `media_type`, `byte_size`, `width`, `height` | Measured from the file |
| `sha256` | Fingerprint of the original bytes |
| `created_at` | Time with time zone |

`width` and `height` describe the stored pixels. A photo may also contain a rotation instruction,
which these values and future defect positions must treat consistently.

## Migrations

A migration is a versioned change to the tables. The application never runs migrations itself.
Run these commands from `backend/`. They change the `iqip` database named in `.env`.

| Command | Purpose |
| --- | --- |
| `.\.venv\Scripts\python.exe -m alembic upgrade head` | Apply all new migrations |
| `.\.venv\Scripts\python.exe -m alembic current` | Show the applied version |
| `.\.venv\Scripts\python.exe -m alembic check` | Report model changes without a migration |
| `.\.venv\Scripts\python.exe -m alembic upgrade head --sql` | Print the SQL without running it |

**`alembic downgrade` can delete tables and their data.** Do not use it on `iqip` without a backup.

To change the tables:

1. Edit `app/db/models.py`.
2. Create a draft: `.\.venv\Scripts\python.exe -m alembic revision --autogenerate --rev-id 0002 -m "describe the change"`.
3. Review and correct the draft. Alembic does not notice changed `CHECK` constraints, so a new
   allowed value, such as another inspection target, must be added by hand.
4. Run the tests, which apply, reverse and compare the migrations.

## Images and backups

Image files are in `data/images/`, not in PostgreSQL. **A complete backup needs both** the database
and this folder.

If the connection breaks at the exact moment a record is saved, its image file is kept, because the
record may exist. This can leave a file without a record, which is harmless.
