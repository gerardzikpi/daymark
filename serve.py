"""Production Waitress server runner for Daymark."""

import logging
import os
import sys

from waitress import serve

from app import app


def _int_env(name: str, default: int, minimum: int = 1, maximum: int | None = None) -> int:
    raw = os.environ.get(name, "").strip()
    if not raw:
        return default
    try:
        value = int(raw)
    except ValueError as exc:
        raise ValueError(f"{name} must be an integer, got {raw!r}") from exc
    if value < minimum:
        raise ValueError(f"{name} must be >= {minimum}, got {value}")
    if maximum is not None and value > maximum:
        raise ValueError(f"{name} must be <= {maximum}, got {value}")
    return value


def get_server_config() -> dict:
    """Build Waitress serve() keyword arguments from environment variables."""
    host = os.environ.get("HOST", "").strip() or "0.0.0.0"
    return {
        "host": host,
        "port": _int_env("PORT", 5000, minimum=1, maximum=65535),
        "threads": _int_env("WAITRESS_THREADS", 4, minimum=1),
        "connection_limit": _int_env("WAITRESS_CONNECTION_LIMIT", 1000, minimum=1),
        "channel_timeout": _int_env("WAITRESS_CHANNEL_TIMEOUT", 120, minimum=1),
    }


def main() -> None:
    logging.basicConfig(
        level=os.environ.get("LOG_LEVEL", "INFO").upper(),
        format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    )
    try:
        config = get_server_config()
    except ValueError as exc:
        logging.getLogger("serve").error("Invalid server configuration: %s", exc)
        sys.exit(1)

    logging.getLogger("serve").info(
        "Starting Waitress on %s:%s (threads=%s, connection_limit=%s, channel_timeout=%ss)",
        config["host"],
        config["port"],
        config["threads"],
        config["connection_limit"],
        config["channel_timeout"],
    )
    serve(app, **config)


if __name__ == "__main__":
    main()
