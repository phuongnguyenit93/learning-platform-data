#!/usr/bin/env python3
"""Shared MySQL connection helper for database scripts.

Running this file performs a connection-only health check:
open a connection, then close it. No SQL, queries, commits, or imports.

    python script/database/connect-mysql-db.py
    python script/database/connect-mysql-db.py --env-file script/database/.env.mysql

Expected KEY=VALUE variables (via environment or .env.mysql):
    MYSQL_HOST=your-oci-public-ip-or-host
    MYSQL_PORT=3306
    MYSQL_USER=your_user
    MYSQL_PASSWORD=your_password
    # Optional:
    # MYSQL_DATABASE=your_database
    # MYSQL_SSL_MODE=REQUIRED   # DISABLED | REQUIRED (default) | VERIFY_CA | VERIFY_IDENTITY
    # MYSQL_SSL_CA=path/to/ca.pem
    # MYSQL_CONNECT_TIMEOUT=10
"""

from __future__ import annotations

import argparse
import os
from pathlib import Path
import re
import ssl
from typing import Any


SCRIPT_DIR = Path(__file__).resolve().parent
REPO_ROOT = SCRIPT_DIR.parents[1]
DEFAULT_ENV_FILE = SCRIPT_DIR / ".env.mysql"
FALLBACK_ENV_FILE = REPO_ROOT / ".env.mysql"
DATABASE_RE = re.compile(r"[A-Za-z0-9_$#\-]+\Z")
VALID_SSL_MODES = frozenset({"DISABLED", "REQUIRED", "VERIFY_CA", "VERIFY_IDENTITY"})


class MySQLConnectionError(Exception):
    """An expected connection configuration problem safe to display."""


def load_env_file(path: Path, *, required: bool = False) -> None:
    """Load simple KEY=VALUE variables; the process environment wins."""
    if not path.is_file():
        if required:
            raise MySQLConnectionError(f"Environment file not found: {path}")
        return
    for line_number, line in enumerate(path.read_text(encoding="utf-8-sig").splitlines(), 1):
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        if "=" not in line:
            raise MySQLConnectionError(f"Invalid KEY=VALUE at {path}:{line_number}")
        key, value = (part.strip() for part in line.split("=", 1))
        if not re.fullmatch(r"[A-Z][A-Z0-9_]*", key):
            raise MySQLConnectionError(f"Invalid variable name at {path}:{line_number}")
        if len(value) >= 2 and value[0] == value[-1] and value[0] in ('"', "'"):
            value = value[1:-1]
        os.environ.setdefault(key, value)


def _parse_int_env(name: str, default: int, *, minimum: int, maximum: int) -> int:
    raw = os.environ.get(name, "").strip()
    if not raw:
        return default
    try:
        value = int(raw)
    except ValueError as exc:
        raise MySQLConnectionError(f"{name} must be an integer") from exc
    if not (minimum <= value <= maximum):
        raise MySQLConnectionError(f"{name} must be between {minimum} and {maximum}")
    return value


def config_from_env() -> dict[str, Any]:
    """Validate required MySQL settings without exposing their values."""
    required = ("MYSQL_HOST", "MYSQL_USER", "MYSQL_PASSWORD")
    missing = [name for name in required if not os.environ.get(name)]
    if missing:
        raise MySQLConnectionError(
            "Missing " + ", ".join(missing)
            + f". Configure environment variables or {DEFAULT_ENV_FILE.name}."
        )

    port = _parse_int_env("MYSQL_PORT", 3306, minimum=1, maximum=65535)
    connect_timeout = _parse_int_env("MYSQL_CONNECT_TIMEOUT", 10, minimum=1, maximum=300)

    database = os.environ.get("MYSQL_DATABASE", "").strip()
    if database and not DATABASE_RE.fullmatch(database):
        raise MySQLConnectionError("MYSQL_DATABASE contains unsupported characters")

    ssl_mode = os.environ.get("MYSQL_SSL_MODE", "REQUIRED").strip().upper() or "REQUIRED"
    if ssl_mode not in VALID_SSL_MODES:
        raise MySQLConnectionError(
            "MYSQL_SSL_MODE must be one of: " + ", ".join(sorted(VALID_SSL_MODES))
        )

    ssl_ca = os.environ.get("MYSQL_SSL_CA", "").strip()
    if ssl_mode in ("VERIFY_CA", "VERIFY_IDENTITY") and not ssl_ca:
        raise MySQLConnectionError(f"MYSQL_SSL_CA is required when MYSQL_SSL_MODE={ssl_mode}")
    if ssl_ca and not Path(ssl_ca).is_file():
        raise MySQLConnectionError(f"MYSQL_SSL_CA file not found: {ssl_ca}")

    return {
        "host": os.environ["MYSQL_HOST"].strip(),
        "port": port,
        "user": os.environ["MYSQL_USER"].strip(),
        "password": os.environ["MYSQL_PASSWORD"],
        "database": database,
        "ssl_mode": ssl_mode,
        "ssl_ca": ssl_ca,
        "connect_timeout": connect_timeout,
    }


def _build_ssl_context(ssl_mode: str, ssl_ca: str) -> ssl.SSLContext | None:
    if ssl_mode == "DISABLED":
        return None
    if ssl_mode == "REQUIRED":
        if ssl_ca:
            ctx = ssl.create_default_context(cafile=ssl_ca)
            ctx.check_hostname = False
            ctx.verify_mode = ssl.CERT_NONE
            return ctx
        ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
        ctx.check_hostname = False
        ctx.verify_mode = ssl.CERT_NONE
        return ctx
    ctx = ssl.create_default_context(cafile=ssl_ca)
    ctx.check_hostname = ssl_mode == "VERIFY_IDENTITY"
    ctx.verify_mode = ssl.CERT_REQUIRED
    return ctx


def connect(config: dict[str, Any]):
    """Return (pymysql driver, open connection); caller must close it."""
    try:
        import pymysql
        from pymysql.constants import CLIENT
    except ImportError as exc:
        raise MySQLConnectionError(
            "Python driver missing. Install with: python -m pip install pymysql cryptography"
        ) from exc

    kwargs: dict[str, Any] = {
        "host": config["host"],
        "port": config["port"],
        "user": config["user"],
        "password": config["password"],
        "charset": "utf8mb4",
        "connect_timeout": config["connect_timeout"],
        "autocommit": False,
        # Match Oracle rowcount semantics (matched rows rather than changed rows).
        "client_flag": CLIENT.FOUND_ROWS,
    }
    if config.get("database"):
        kwargs["database"] = config["database"]

    ssl_context = _build_ssl_context(config["ssl_mode"], config.get("ssl_ca", ""))
    if ssl_context is not None:
        kwargs["ssl"] = ssl_context

    connection = pymysql.connect(**kwargs)
    return pymysql, connection


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--env-file", type=Path, default=DEFAULT_ENV_FILE)
    args = parser.parse_args(argv)
    if argv is None:
        import sys
        raw_args = sys.argv[1:]
    else:
        raw_args = argv
    explicitly_provided = any(
        item == "--env-file" or item.startswith("--env-file=")
        for item in raw_args
    )

    try:
        if explicitly_provided:
            load_env_file(args.env_file, required=True)
        else:
            env_path = DEFAULT_ENV_FILE if DEFAULT_ENV_FILE.is_file() else FALLBACK_ENV_FILE
            load_env_file(env_path, required=False)
        config = config_from_env()
        _, connection = connect(config)
    except MySQLConnectionError as exc:
        print(f"CONNECT_FAILED: {exc}")
        return 1
    except Exception as exc:
        # Never print host, credentials, SQL bind values, or raw driver messages.
        code = exc.args[0] if getattr(exc, "args", None) and isinstance(exc.args[0], int) else None
        suffix = f" (code={code})" if code is not None else ""
        print(f"CONNECT_FAILED: {type(exc).__name__}{suffix}")
        return 1

    try:
        print("CONNECT_OK: MySQL connection established; no SQL executed.")
    finally:
        connection.close()
    print("DISCONNECT_OK: MySQL connection closed.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
