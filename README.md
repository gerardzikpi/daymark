# Daymark

A private, server-backed todo-list app built with Flask, Flask-SQLAlchemy, and SQLite.

## Run locally

Python 3.14 is configured in the Pipfile.

```powershell
pipenv install
pipenv run python serve.py
```

Waitress binds to `0.0.0.0` on port `5000` by default, so the app is reachable by the hosting platform and not just from localhost. It creates its SQLite database at `instance/minitodo.sqlite3` on startup and saves a randomly generated session key in `instance/.secret_key` if `SECRET_KEY` is not set. The included `Procfile` starts the same server on Procfile-compatible platforms.

Configure `PORT` (normally supplied by the platform), `SECRET_KEY`, and a persistent `DATABASE_URL` for deployment. Set `SESSION_COOKIE_SECURE=1` when HTTPS is enabled. Waitress can be tuned with `WAITRESS_THREADS` (default `4`), `WAITRESS_CONNECTION_LIMIT` (default `1000`), and `WAITRESS_CHANNEL_TIMEOUT` in seconds (default `120`); invalid values stop startup with a clear error. For multiple app instances, use the same strong `SECRET_KEY` on each instance and a shared database. Terminate HTTPS at the platform or a trusted reverse proxy. Sessions remain logged in for up to 30 days unless the user logs out.

## Tests

```powershell
pipenv run python -m unittest discover -s tests
```
