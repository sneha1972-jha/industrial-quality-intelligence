# 0001: Foundation tooling

- Status: accepted
- Date: 2026-12-26

## Context

The project starts with a small team and development machines with about 6 GB of RAM.
Tools should be light, widely used and easy to understand.

## Decisions

| Decision | Reason |
| --- | --- |
| One repository, two independent apps | An API change and its interface update can be reviewed together. |
| Python 3.13 only | Everyone runs one version, and ML packages often support the newest Python late. |
| `pip` and `venv` | Included with Python, so there is no extra tool to install. |
| Direct Python dependencies pinned in `pyproject.toml`, all others in `constraints.txt` | Installs are repeatable without an extra tool. |
| App factory without a global `app` object | Importing the code never reads a personal `.env`, so tests stay independent. |
| `httpx2` for tests | Starlette's test client requires it and has deprecated `httpx`. |
| Oxlint instead of ESLint | One small dependency covers TypeScript, React and accessibility checks. |
| CORS instead of a development proxy | The two apps stay independent and behave alike in development and production. |
| One root `.env` file | One place for local configuration. The frontend also runs locally without it. |

## Consequences

- Only variables starting with `VITE_` reach the browser, and they must never hold secrets.
- `VITE_API_BASE_URL` is fixed when the frontend is built, so changing it needs a new build.
  Production builds fail if it is missing or invalid, instead of silently using `localhost`.
- `constraints.txt` pins versions but not file hashes. Consider hashes before production.
- The backend starts with `uvicorn app.main:create_app --factory`.
