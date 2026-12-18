# Daymark

A private, server-backed todo-list app built with Flask, Flask-SQLAlchemy, and SQLite.

## Run locally

Python 3.14 is configured in the Pipfile.

```powershell
pipenv install
pipenv run python app.py
```

Open `http://127.0.0.1:5000`. The app creates its SQLite database at `instance/minitodo.sqlite3` on startup and saves a randomly generated session key in `instance/.secret_key` if `SECRET_KEY` is not set. Set `DATABASE_URL` to use another SQLAlchemy database URL. `PORT` controls the listen port.

For production, configure a strong, stable `SECRET_KEY` (shared across app instances), a persistent `DATABASE_URL`, and HTTPS at the hosting layer. Sessions remain logged in for up to 30 days unless the user logs out.

## Tests

```powershell
pipenv run python -m unittest discover -s tests
```
