"""Production Waitress server runner."""

import logging
import os

from waitress import serve

from wsgi import application


def _int_env(name: str, default: int, minimum: int = 1) -> int:
    raw = os.environ.get(name, "").strip()
    if not raw:
        return default
    try:
        value = int(raw)
    except ValueError as exc:
        raise ValueError(f"{name} must be an integer, got {raw!r}") from exc
    if value < minimum:
        raise ValueError(f"{name} must be >= {minimum}, got {value}")
    return value


def get_server_config() -> dict:
    """Build Waitress serve() keyword arguments from environment variables."""
    return {
        "host": os.environ.get("HOST", "0.0.0.0"),
        "port": _int_env("PORT", 8000, minimum=1),
        "threads": _int_env("WAITRESS_THREADS", 4, minimum=1),
        "connection_limit": _int_env("WAITRESS_CONNECTION_LIMIT", 100, minimum=1),
        "channel_timeout": _int_env("WAITRESS_CHANNEL_TIMEOUT", 120, minimum=1),
        "ident": os.environ.get("WAITRESS_IDENT", "todo-app"),
    }


def main() -> None:
    logging.basicConfig(
        level=os.environ.get("LOG_LEVEL", "INFO").upper(),
        format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    )
    config = get_server_config()
    logging.getLogger("serve").info(
        "Starting Waitress on %s:%s (threads=%s)",
        config["host"],
        config["port"],
        config["threads"],
    )
    serve(application, **config)


if __name__ == "__main__":
    main()
