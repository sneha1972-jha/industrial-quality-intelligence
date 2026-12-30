# Runbook: accounts and security

Commands use Windows PowerShell and start in the repository root.

## Update an existing installation to Phase 8

After the update, nobody can use IQIP without an account. Existing inspections, images, results and
reviews stay unchanged.

1. Stop the backend.
2. Back up the database. `pg_dump` asks for the password of `iqip_app`:

   ```powershell
   & "C:\Program Files\PostgreSQL\17\bin\pg_dump.exe" -h localhost -U iqip_app -d iqip -F c -f "$HOME\iqip-before-phase-8.dump"
   ```

3. Install the new dependency and update the tables:

   ```powershell
   cd backend
   .\.venv\Scripts\python.exe -m pip install -c constraints.txt -e ".[dev]"
   .\.venv\Scripts\python.exe -m alembic upgrade head
   ```

4. Create the first administrator. The password stays invisible while you type:

   ```powershell
   .\.venv\Scripts\python.exe -m app.manage create-admin
   ```

   If you work alone, answer `y` to also allow inspections, reviews and reports.

5. Start the backend and log in at http://localhost:5173.

**Going back:** `alembic downgrade 0002` deletes all accounts, sessions and the complete audit log, and
the link between reviews and accounts. Make a new backup first.

## Everyday tasks

| Task | Where |
| --- | --- |
| New person | **Users** > **New account**. Hand over the temporary password personally. |
| Forgotten password | **Users** > select the person > **Reset password** |
| Person leaves | **Users** > select the person > clear **The person can log in** > **Save changes** |
| Lost or stolen device | **Users** > select the person > **End all sessions**, then **Reset password** |
| Who did what? | **Audit log**, filter by action or user name |

Accounts cannot be deleted, because reviews and the audit log refer to them.

## Nobody can log in as administrator

On the computer that runs the backend, from `backend/`:

```powershell
.\.venv\Scripts\python.exe -m app.manage reset-password
```

The audit log records it without a user name, because the command has no logged-in person.

## A suspicious login

1. Filter the audit log by **Login failed** and by the user name. Unknown user names are not stored,
   because people sometimes type their password into that field.
2. End all sessions of the account and reset its password.
3. Look at the actions of the account since the last trustworthy login.

"Too many attempts" ends by itself after 15 minutes at the latest.
