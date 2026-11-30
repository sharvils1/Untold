"""Throwaway PostgreSQL for database tests.

Starts a private instance from locally installed PostgreSQL binaries: temp data directory,
127.0.0.1 only, random port, random password (memory only), deleted afterwards. It never touches an
installed PostgreSQL service. Set PG_BIN to a PostgreSQL `bin` directory to override discovery.
"""

import glob
import json
import os
import secrets
import shutil
import socket
import subprocess
import tempfile
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path

import psycopg
from psycopg import sql

REPO_ROOT = Path(__file__).resolve().parents[1]
SHIM_SQL = REPO_ROOT / "tests" / "integration" / "sql" / "supabase_shim.sql"
MIGRATIONS = REPO_ROOT / "database" / "migrations"


def find_pg_bin() -> Path | None:
    candidates: list[Path] = []
    if os.environ.get("PG_BIN"):
        candidates.append(Path(os.environ["PG_BIN"]))
    found = shutil.which("initdb")
    if found:
        candidates.append(Path(found).parent)
    for pattern in (r"C:\Program Files\PostgreSQL\*\bin", "/usr/lib/postgresql/*/bin"):
        candidates += [Path(p) for p in sorted(glob.glob(pattern), reverse=True)]
    for c in candidates:
        if shutil.which("initdb", path=str(c)) and shutil.which("pg_ctl", path=str(c)):
            return c
    return None


def _free_port() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


class TempPostgres:
    def __init__(self, bin_dir: Path):
        self.bin = bin_dir
        self.root = Path(tempfile.mkdtemp(prefix="untold-pg-"))
        self.data = self.root / "data"
        self.port = _free_port()
        self._password = secrets.token_urlsafe(16)
        self._counter = 0

    def _exe(self, name: str) -> str:
        path = shutil.which(name, path=str(self.bin))
        assert path, name
        return path

    def start(self) -> None:
        pwfile = self.root / "pw"
        pwfile.write_text(self._password)
        subprocess.run(
            [
                self._exe("initdb"), "-D", str(self.data), "-U", "postgres",
                "-A", "scram-sha-256", f"--pwfile={pwfile}", "-E", "UTF8", "--no-locale",
            ],
            capture_output=True, text=True, check=True, timeout=180,
        )  # fmt: skip
        pwfile.unlink()
        subprocess.run(
            [
                self._exe("pg_ctl"), "-D", str(self.data), "-w", "-t", "90",
                "-l", str(self.root / "server.log"),
                "-o", f"-p {self.port} -c listen_addresses=127.0.0.1 -c fsync=off",
                "start",
            ],
            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=True, timeout=180,
        )  # fmt: skip

    def stop(self) -> None:
        subprocess.run(
            [self._exe("pg_ctl"), "-D", str(self.data), "-m", "immediate", "-w", "stop"],
            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=120, check=False,
        )  # fmt: skip
        shutil.rmtree(self.root, ignore_errors=True)

    def connect(self, dbname: str = "postgres") -> psycopg.Connection:
        return psycopg.connect(
            host="127.0.0.1", port=self.port, user="postgres", password=self._password,
            dbname=dbname, autocommit=True,
        )  # fmt: skip

    def app_url(self, dbname: str, host: str = "127.0.0.1", port: int | None = None) -> str:
        """postgresql:// URL for the restricted `app_login` role (created by the shim)."""
        if not getattr(self, "_app_password_set", False):
            self._app_password = secrets.token_urlsafe(16)
            with self.connect() as c:
                c.execute(
                    sql.SQL("alter role app_login with password {}").format(
                        sql.Literal(self._app_password)
                    )
                )
            self._app_password_set = True
        return f"postgresql://app_login:{self._app_password}@{host}:{port or self.port}/{dbname}"

    @staticmethod
    def unused_port() -> int:
        return _free_port()

    def version(self) -> str:
        with self.connect() as c:
            return c.execute("show server_version").fetchone()[0]

    def create_database(self, template: str | None = None) -> str:
        self._counter += 1
        name = f"t{self._counter}_{secrets.token_hex(3)}"
        stmt = sql.SQL("create database {}").format(sql.Identifier(name))
        if template:
            stmt += sql.SQL(" template {}").format(sql.Identifier(template))
        with self.connect() as c:
            c.execute(stmt)
        return name

    def drop_database(self, name: str) -> None:
        with self.connect() as c:
            c.execute(
                sql.SQL("drop database if exists {} with (force)").format(sql.Identifier(name))
            )


def apply_sql(conn: psycopg.Connection, path: Path) -> None:
    conn.execute(path.read_text(encoding="utf-8"))  # no params: simple protocol, multi-statement


def apply_shim(conn: psycopg.Connection) -> None:
    apply_sql(conn, SHIM_SQL)


def apply_migration(conn: psycopg.Connection, name: str = "0001_profiles.sql") -> None:
    apply_sql(conn, MIGRATIONS / name)


@contextmanager
def acting_as(
    conn: psycopg.Connection, role: str, user_id: object | None = None
) -> Iterator[psycopg.Connection]:
    """Run statements inside one transaction as `role`, with JWT claims for `user_id` (like PostgREST)."""
    with conn.transaction():
        conn.execute(sql.SQL("set local role {}").format(sql.Identifier(role)))
        if user_id is not None:
            claims = json.dumps({"sub": str(user_id), "role": role})
            conn.execute("select set_config('request.jwt.claims', %s, true)", [claims])
        yield conn
        # SET LOCAL survives a nested savepoint release, so restore the session role explicitly.
        conn.execute("reset role")
