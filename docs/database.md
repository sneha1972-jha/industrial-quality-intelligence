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

Then set both database addresses in `.env`, as described in the [README](../README.md#4-configuration).

## Tables

```text
inspections 1 ───< images
inspections 1 ───< analyses 1 ───< detections
inspections 1 ───< reviews  1 ───< review_findings >─── 1 detections
users       1 ───< user_roles, user_sessions
users       1 ───< inspections (created_by_id), reviews (reviewer_id), audit_events (optional)
```

| `inspections` | Meaning |
| --- | --- |
| `id` | UUID |
| `target` | `steel_surface`, `weld` or `casting` |
| `imaging_method` | `visual` or `radiographic` |
| `stage` | `incoming`, `in_process` or `final` |
| `batch_reference` | Optional, up to 100 characters |
| `status` | `pending`, `processing`, `completed` or `failed`. Progress of the newest analysis, not a quality decision. |
| `review_status` | `not_reviewed`, `accepted`, `rejected` or `needs_follow_up`. Copy of the newest human decision about the newest result. |
| `created_by_id` | The account, or empty for inspections from before Phase 8 |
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
so the upright image can have swapped sides.

| `analyses` | One attempt to analyse an image. Old attempts are never changed. |
| --- | --- |
| `inspection_id`, `image_id` | What was analysed |
| `status` | `running`, `succeeded` or `failed`. The database allows one `running` per inspection. |
| `created_at`, `started_at`, `finished_at` | Times |
| `error_code` | Required after a failure |
| `model_kind`, `model_name`, `model_version`, `model_sha256` | The exact model. Required after a success. |
| `schema_version`, `confidence_threshold` | How the result was made |
| `image_width`, `image_height` | Size of the upright image |

| `detections` | One possible defect |
| --- | --- |
| `position` | 1 has the highest confidence |
| `class_id`, `class_name`, `class_label` | Defect class, with the name from the dataset and in English |
| `confidence` | Score from 0 to 1, not a probability |
| `x1`, `y1`, `x2`, `y2` | Box in pixels of the upright image |

| `reviews` | One decision of a person. Reviews are only added. |
| --- | --- |
| `request_id` | Unique, so that a repeated request is saved once |
| `analysis_id` | The result that the person saw, or empty |
| `reviewer` | Name at the time of the review |
| `reviewer_id` | The account. Empty for reviews from before Phase 8, whose name was typed and not verified. |
| `decision`, `notes`, `created_at` | The decision |

`review_findings` holds the `verdict` for each detection: `confirmed`, `rejected` or `flagged`.

| Accounts and security (migration `0003`) | Meaning |
| --- | --- |
| `users` | User name, full name, Argon2id hash of the password. Accounts are blocked, never deleted. |
| `user_roles` | One row for each role of a person |
| `user_sessions` | SHA-256 of the session token and the times. Never the token itself. |
| `login_attempts` | Failed logins of the last minutes, to slow down guessing |
| `audit_events` | Who did what, and when. A trigger refuses `UPDATE`, `DELETE` and `TRUNCATE`. |

Model weights are never stored in PostgreSQL. `model_sha256` identifies the exact file.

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
Going back from `0003` deletes all accounts and the complete audit log. The
[runbook](runbooks/accounts-and-security.md) contains the backup command and the update steps.

To change the tables:

1. Edit `app/db/models.py`.
2. Create a draft: `.\.venv\Scripts\python.exe -m alembic revision --autogenerate --rev-id 0004 -m "describe the change"`.
3. Review and correct the draft. Alembic does not notice changed `CHECK` constraints, so a new
   allowed value, such as another inspection target, must be added by hand.
4. Run the tests, which apply, reverse and compare the migrations.

## Images and backups

Image files are in `data/images/`, not in PostgreSQL. **A complete backup needs both** the database
and this folder.

If the connection breaks at the exact moment a record is saved, its image file is kept, because the
record may exist. This can leave a file without a record, which is harmless.
