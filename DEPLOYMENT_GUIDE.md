# StateSync deployment guide (Render + PostgreSQL)

This update prepares StateSync for a shared online server. It does not publish the site automatically; you must create/authorize the hosting account and deploy the repository.

## What's added
- Environment-based `SECRET_KEY`, `DEBUG`, hosts, CSRF origins and database configuration.
- PostgreSQL support through `DATABASE_URL`; SQLite remains the local fallback.
- WhiteNoise static-file serving and `collectstatic` build step.
- Gunicorn production WSGI command.
- `/health/` endpoint for hosting health checks.
- Render blueprint (`render.yaml`) and build script (`build.sh`).
- Production HTTPS, secure session/CSRF cookies, HSTS and content-type protections when `DEBUG=False`.

## Deploy on Render
1. Create a GitHub repository and upload this project folder (do not upload `venv/`, `db.sqlite3`, `.env`, or secrets).
2. Sign in to Render and connect the repository.
3. Choose **New > Blueprint** and select the repository containing `render.yaml`.
4. Review the proposed web service and PostgreSQL database, then approve creation.
5. Wait for the build and deployment to finish. Open the generated `https://...onrender.com` URL.
6. Test registration, login, project creation, autosave, manual sync, history, devices, security and analytics from a second browser/device.

If Render's free PostgreSQL offering is unavailable or has an expiry/usage restriction, choose a currently supported persistent PostgreSQL plan/provider before using the site for important work. A free web service may sleep when idle; the first request can take time to wake.

## Important deployment notes
- `render.yaml` is a starter blueprint. Review the plan/pricing and database availability in your Render account before approving; hosting providers can change their free-tier policies.
- The default generated Render hostname is `statesync-web.onrender.com`. If Render assigns a different hostname, update `ALLOWED_HOSTS` and `CSRF_TRUSTED_ORIGINS` in the service environment to match it.
- Do not commit `.env`, database passwords, API keys or production secrets.
- The production database must be shared and persistent for cross-device sync. SQLite on an ephemeral web filesystem is not suitable.
- The current device registry is a remembered browser record; it is not device attestation and removing a device record does not erase that device's local IndexedDB data.
- The current offline mode retains drafts locally in IndexedDB; authenticated pages still require the server to be reachable for cross-device recovery.
- Use HTTPS. Do not set `DEBUG=True` on a public deployment.

## Local development remains the same
On Windows, double-click `START_STATESYNC.bat`. It creates/uses a local virtual environment, installs the expanded requirements, migrates SQLite and starts Django's development server.

For a production configuration check after setting environment variables:
```bash
python manage.py check --deploy
```

The deployment is not complete until the live site is tested from a second device on a different network and the same account can retrieve a server-synced project.
