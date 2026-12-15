import os
from pathlib import Path


_backends = {}


def database_config(db_type=None, database_url=None, sqlite_path=None):
    db_type = (db_type or os.getenv("DB_TYPE", "sqlite")).strip().lower()
    database_url = database_url or os.getenv("DATABASE_URL")

    if db_type in ("postgres", "postgresql", "pg"):
        db_type = "postgresql"
        if not database_url:
            raise RuntimeError("DATABASE_URL is required when DB_TYPE=postgresql")
    else:
        db_type = "sqlite"
        if sqlite_path:
            resolved_sqlite_path = sqlite_path
        else:
            resolved_sqlite_path = os.getenv(
                "SQLITE_PATH",
                str(Path(__file__).resolve().parents[2] / "runtime" / "expense_checker.db"),
            )
        if database_url and database_url.startswith("sqlite:"):
            from urllib.parse import urlparse, unquote
            parsed = urlparse(database_url)
            if parsed.scheme == "sqlite":
                resolved_sqlite_path = ":memory:" if parsed.path in ("", "/:memory:") else unquote(parsed.path)
                if resolved_sqlite_path.startswith("/") and os.name == "nt" and len(resolved_sqlite_path) > 2:
                    resolved_sqlite_path = resolved_sqlite_path[1:]
        database_url = None

    return db_type, database_url, resolved_sqlite_path if db_type == "sqlite" else None


def get_database(db_type=None, database_url=None, sqlite_path=None):
    db_type, database_url, resolved_sqlite_path = database_config(db_type, database_url, sqlite_path)
    key = (db_type, database_url or "", resolved_sqlite_path or "")
    if key not in _backends:
        if db_type == "postgresql":
            from .postgresql import PostgreSQLBackend
            _backends[key] = PostgreSQLBackend(database_url)
        else:
            from .sqlite import SQLiteBackend
            _backends[key] = SQLiteBackend(resolved_sqlite_path)
    return _backends[key]
