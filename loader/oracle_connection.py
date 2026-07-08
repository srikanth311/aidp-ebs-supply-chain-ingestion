"""Shared, wallet-safe Oracle connection helpers for the demo repository."""

from __future__ import annotations

import os
import tempfile
import zipfile
from contextlib import contextmanager
from pathlib import Path
from typing import Iterator


PROTECTED_SCHEMAS = {
    "SYS",
    "SYSTEM",
    "APPS",
    "APPLSYS",
    "AP",
    "AR",
    "PO",
    "INV",
    "GL",
    "XLA",
    "CE",
    "IBY",
    "ZX",
    "FA",
    "OKC",
    "OKS",
    "CS",
    "FUN",
    "HR",
    "OE",
}


def load_env_file(path: str | Path | None) -> None:
    """Load simple KEY=VALUE settings without replacing exported variables."""
    if not path:
        return
    env_path = Path(path).expanduser().resolve()
    if not env_path.is_file():
        raise FileNotFoundError(f"Environment file not found: {env_path}")

    for raw_line in env_path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        key = key.strip()
        value = value.strip().strip('"').strip("'")
        if key:
            os.environ.setdefault(key, value)


def require_setting(name: str) -> str:
    value = os.getenv(name, "").strip()
    if not value:
        raise ValueError(f"Required setting is missing: {name}")
    return value


def _safe_extract_wallet(archive_path: Path, destination: Path) -> Path:
    with zipfile.ZipFile(archive_path) as archive:
        root = destination.resolve()
        for member in archive.infolist():
            target = (root / member.filename).resolve()
            if root != target and root not in target.parents:
                raise ValueError(f"Unsafe wallet archive path: {member.filename}")
        archive.extractall(root)

    tns_files = list(destination.rglob("tnsnames.ora"))
    if not tns_files:
        raise ValueError("Wallet ZIP does not contain tnsnames.ora")
    return tns_files[0].parent


def _resolve_optional_path(value: str) -> Path | None:
    if not value.strip():
        return None
    path = Path(value).expanduser()
    if not path.is_absolute():
        path = Path.cwd() / path
    return path.resolve()


@contextmanager
def oracle_connection(env_file: str | Path | None = None) -> Iterator[object]:
    """Yield an oracledb connection and clean up temporary wallet material."""
    load_env_file(env_file)

    try:
        import oracledb
    except ImportError as exc:
        raise RuntimeError(
            "Python package 'oracledb' is not installed. Run pip install -r requirements.txt."
        ) from exc

    user = require_setting("ORACLE_USER")
    password = require_setting("ORACLE_PASSWORD")
    dsn = require_setting("ORACLE_DSN")
    driver_mode = os.getenv("ORACLE_DRIVER_MODE", "thin").strip().lower()
    wallet_zip = _resolve_optional_path(os.getenv("ORACLE_WALLET_ZIP", ""))
    wallet_password = os.getenv("ORACLE_WALLET_PASSWORD", "").strip() or None
    client_lib_dir = _resolve_optional_path(os.getenv("ORACLE_CLIENT_LIB_DIR", ""))

    if driver_mode not in {"thin", "thick"}:
        raise ValueError("ORACLE_DRIVER_MODE must be 'thin' or 'thick'")
    if wallet_zip and not wallet_zip.is_file():
        raise FileNotFoundError(f"Wallet ZIP not found: {wallet_zip}")

    with tempfile.TemporaryDirectory(prefix="aidp_sc_wallet_") as temp_dir:
        wallet_dir = None
        if wallet_zip:
            wallet_dir = _safe_extract_wallet(wallet_zip, Path(temp_dir))

        if driver_mode == "thick":
            init_args: dict[str, str] = {}
            if client_lib_dir:
                init_args["lib_dir"] = str(client_lib_dir)
            if wallet_dir:
                init_args["config_dir"] = str(wallet_dir)
            oracledb.init_oracle_client(**init_args)

        connect_args: dict[str, object] = {
            "user": user,
            "password": password,
            "dsn": dsn,
        }
        if wallet_dir:
            connect_args["config_dir"] = str(wallet_dir)
            if driver_mode == "thin":
                connect_args["wallet_location"] = str(wallet_dir)
                if wallet_password:
                    connect_args["wallet_password"] = wallet_password

        connection = oracledb.connect(**connect_args)
        try:
            yield connection
        finally:
            connection.close()


def current_schema(connection: object) -> str:
    with connection.cursor() as cursor:
        cursor.execute("select sys_context('USERENV', 'CURRENT_SCHEMA') from dual")
        return str(cursor.fetchone()[0]).upper()


def assert_safe_demo_schema(connection: object) -> str:
    """Refuse administrative and well-known EBS application schemas."""
    schema = current_schema(connection)
    expected = os.getenv("ORACLE_EXPECTED_SCHEMA", "").strip().upper()
    confirmation = os.getenv("DEMO_LOAD_CONFIRM", "").strip().upper()

    if schema in PROTECTED_SCHEMAS:
        raise PermissionError(f"Refusing to modify protected schema: {schema}")
    if not expected:
        raise PermissionError("ORACLE_EXPECTED_SCHEMA is required for schema changes and loads")
    if schema != expected:
        raise PermissionError(
            f"Connected schema {schema} does not match ORACLE_EXPECTED_SCHEMA={expected}"
        )
    if confirmation != "YES":
        raise PermissionError("Set DEMO_LOAD_CONFIRM=YES after verifying the demo schema")
    return schema
