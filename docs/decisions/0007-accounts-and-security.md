# 0007: Accounts and security

- Status: Proposed, valid when the Phase 8 pull request is merged
- Date: 2026-12-30

## Context

Phase 8 adds accounts, roles and an audit log. A quality decision must belong to a known person, and
nobody may see or change more than their work needs. IQIP still runs on one computer.

## Decisions

| Topic | Decision | Reason |
| --- | --- | --- |
| Passwords | Argon2id through `argon2-cffi`, 19 MiB of memory per check | Modern, slow to attack and small enough for this computer |
| Password rules | 12 to 128 characters, at least 5 different ones, without the user name | Length helps more than forced symbols |
| Sessions | Random token in an `HttpOnly`, `SameSite=Strict` cookie. The database holds only its SHA-256. | Scripts cannot read it, a stolen database copy contains no usable session, and a session can be ended at once. Signed tokens (JWT) could not be ended early. |
| Session end | 60 minutes without use, 12 hours in total. Also at a logout, new password, new roles or blocked account | Limits the damage of a forgotten browser |
| Permissions | A fixed table in `backend/app/core/permissions.py`. Every endpoint names the permission it needs. | One place to read and test. The frontend only hides what the backend would refuse. |
| Default | Every `/api/` address except the login refuses requests without a session | A forgotten check does not open an endpoint |
| Requests from other websites | `SameSite=Strict`, a check of the `Origin` header and exact CORS origins | Two independent barriers |
| Login attempts | 10 failures per account and 50 per address in 15 minutes | Slows down guessing. Counted in the database, so a restart does not reset it. |
| Lost passwords | An administrator creates a temporary password, valid for 72 hours and only until the first login | Works without an e-mail server |
| First administrator | `python -m app.manage create-admin` on the server | No default account and no password in a file |
| Audit log | Written in the same transaction as the action. A database trigger refuses changes. | No action without an entry, and no entry without an action |
| Reports | Created by the backend, which records the creation and the export | Before, the browser alone knew about them |

### Roles

A person can have several roles and then has the permissions of all of them.

| Permission | Inspector | Quality reviewer | Quality manager | Administrator |
| --- | --- | --- | --- | --- |
| Read inspections, images, results and reviews | Yes | Yes | Yes | |
| Create inspections | Yes | | | |
| Start an analysis | Yes | Yes | | |
| Record a human decision | | Yes | | |
| Create and export reports | | Yes | Yes | |
| Manage accounts and roles | | | | Yes |
| Read the audit log | | | | Yes |

Administrators do not see inspections by default, so that managing accounts and deciding about quality
stay separate. Everybody who may read inspections sees all of them, because colleagues work on the
same parts.

### Old data

- Reviews from before Phase 8 keep their typed name. They have no account and are marked as not verified.
- Old inspections have no creator. Nothing is guessed or filled in.

## Limits

- The owner of the database tables can remove the trigger. The log protects against the application and
  its users, not against the administrator of PostgreSQL. A separate database role and a copy of the log
  on another system belong to Phase 11.
- There is no second factor, no company login (SSO) and no comparison with lists of stolen passwords.
- Somebody can lock another person out for 15 minutes with wrong passwords.
- The audit log has no automatic deletion. It contains user names and IP addresses, so the operator
  must decide how long to keep it.
- "Export started" means that the print dialog was opened. A browser does not tell whether a file was saved.
- Login does not make IQIP ready for a network. HTTPS, a reverse proxy and monitoring are Phase 11.
