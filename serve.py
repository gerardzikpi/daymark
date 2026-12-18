import os

from waitress import serve

from app import app


def _integer_setting(name, default, minimum, maximum):
    value = os.environ.get(name, str(default))
    try:
        parsed = int(value)
    except ValueError as error:
        raise RuntimeError(f"{name} must be an integer.") from error
    if not minimum <= parsed <= maximum:
        raise RuntimeError(f"{name} must be between {minimum} and {maximum}.")
    return parsed


def main():
    serve(
        app,
        host=os.environ.get("HOST", "0.0.0.0"),
        port=_integer_setting("PORT", 5000, 1, 65535),
        threads=_integer_setting("WAITRESS_THREADS", 4, 1, 256),
        connection_limit=_integer_setting(
            "WAITRESS_CONNECTION_LIMIT", 1000, 1, 100000
        ),
        channel_timeout=_integer_setting("WAITRESS_CHANNEL_TIMEOUT", 120, 1, 86400),
    )


if __name__ == "__main__":
    main()
