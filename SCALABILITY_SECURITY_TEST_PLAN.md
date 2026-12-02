# StateSync – Reliability, Security and Scalability Readiness

This plan documents implemented controls and the remaining validation needed for the SNH judging criteria.

## Implemented in this project

- Environment-based production settings for `SECRET_KEY`, `DEBUG`, allowed hosts, CSRF origins and database URL.
- PostgreSQL support through `DATABASE_URL`; SQLite remains the local development fallback.
- Gunicorn, WhiteNoise, static collection build script and a Render blueprint.
- HTTPS-oriented secure cookies, HSTS and security headers when `DEBUG=False`.
- Login-protected workspace actions and owner/editor/viewer access checks.
- Version-based sync conflict detection: stale `base_version` returns HTTP 409 without overwriting the server copy.
- Backup export/import with per-user project scoping and input limits.
- Hosting health endpoint.
- Regression tests for stale-version conflicts, private-project access and backup isolation.

## Run the regression suite on Windows

Open the folder containing `manage.py` in VS Code Terminal, activate the virtual environment, then run:

```powershell
python manage.py check
python manage.py makemigrations --check --dry-run
python manage.py migrate
python manage.py test workspace
```

For production configuration checks after setting production environment variables:

```powershell
python manage.py check --deploy
```

## Deployment validation – required before claiming cross-device readiness

1. Push the project to GitHub. Do not upload `.env`, `venv/`, `db.sqlite3` or secrets.
2. Deploy using `render.yaml` or another host with a persistent PostgreSQL database.
3. Set a strong `SECRET_KEY`, `DEBUG=False`, correct `ALLOWED_HOSTS` and `CSRF_TRUSTED_ORIGINS`.
4. Open the HTTPS deployment on two devices or browser profiles.
5. Sign in to the same account, create and sync a project on device A, then retrieve it on device B.
6. Edit from both devices using the same starting version. Sync one edit, then sync the stale edit; confirm it receives a conflict instead of overwriting the first.
7. Verify a viewer can read a shared project but cannot edit or sync it.
8. Export a backup and verify it contains only the exporting user's projects.
9. Check `/health/`, login, project creation, sync, timeline, notifications and static assets on the deployed site.

## Scalability and feasibility – honest current status

- PostgreSQL-ready deployment configuration is included, but production deployment and load testing are not completed by this ZIP.
- SQLite is for local development/demo use, not high-concurrency production.
- Shared project updates and notification refresh use periodic polling, not WebSockets.
- No measured concurrent-user capacity or response-time benchmark is claimed.
- Further scale work: measured load tests, query monitoring, rate limiting, structured logging, backup/restore drills and WebSocket infrastructure if simultaneous editing is required.

## Claims to make in the presentation

Safe to claim: version-based conflict detection, role-based project access, backup utilities, PostgreSQL-ready deployment configuration and added regression tests.

Do not claim until verified: live production deployment, tested cross-device recovery, WebSocket collaboration, full offline operation, push notifications or a measured concurrent-user capacity.
