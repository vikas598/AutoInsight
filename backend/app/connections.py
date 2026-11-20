"""
AutoInsight — Connection registry (several databases at once)
=============================================================
Which databases AutoInsight can talk to, which ones the user has connected,
and the open SQLAlchemy engines for each.

  * Built-in demo databases come from builtin_connections.json. They reuse the
    reader / writer logins from DATABASE_URL_READ / DATABASE_URL_WRITE, pointed
    at their own database, so no credentials live in the JSON file.
  * Custom databases are added by URI. URIs are encrypted with Fernet before
    they are stored (app store, SQLite) and are never returned by the API or
    written to logs. Reads run in read-only transactions; writes are only
    possible with a separate write URI or an explicit opt-in.

Users: built-in databases are visible to everyone; a database added by URI
is visible only to the user who added it. Each user has their own list of
connected databases (table `user_connections`). Methods take an optional
`user_id`; without one (scripts, tests, and code below the API layer, which
must reach a session's database whoever is looking) nothing is filtered.

There is no global "active database". Every request names its connection,
and code below the API layer reads it from a context variable:

    with use_connection("retail"):
        execute_read_query(...)        # runs against autoinsight_retail

Engines are created the first time a connection is used and closed after
IDLE_TIMEOUT_S without use (they reopen on demand). At most MAX_CONNECTED
connections can be connected at once, so a laptop Postgres isn't swamped.
"""

from __future__ import annotations

import json
import os
import re
import secrets
import threading
import time
from contextlib import contextmanager
from contextvars import ContextVar
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterator

from cryptography.fernet import Fernet, InvalidToken
from dotenv import load_dotenv
from sqlalchemy import text
from sqlalchemy.engine import URL, make_url
from sqlalchemy.exc import ArgumentError, SQLAlchemyError

from app.db import ConnectionManager
from app.services.app_store import DEFAULT_CONNECTION_ID, _connect, _db_path

load_dotenv()

MAX_CONNECTED = 5
IDLE_TIMEOUT_S = 15 * 60
BUILTIN_FILE = Path(__file__).with_name("builtin_connections.json")

_current: ContextVar[str] = ContextVar("autoinsight_connection", default=DEFAULT_CONNECTION_ID)


def current_connection_id() -> str:
    """The connection the current request / graph node works on."""
    return _current.get()


@contextmanager
def use_connection(connection_id: str) -> Iterator[None]:
    """Run the block against `connection_id`."""
    token = _current.set(connection_id)
    try:
        yield
    finally:
        _current.reset(token)


# ---------------------------------------------------------------------------
# Errors (the API maps these to HTTP statuses)
# ---------------------------------------------------------------------------
class ConnectionProblem(Exception):
    """Base class; the message is safe to show to the user."""


class UnknownConnection(ConnectionProblem):
    pass


class ConnectionLimitReached(ConnectionProblem):
    pass


class ConnectionFailed(ConnectionProblem):
    pass


class InvalidConnectionRequest(ConnectionProblem):
    pass


# ---------------------------------------------------------------------------
# Public description of a connection (never contains credentials)
# ---------------------------------------------------------------------------
@dataclass
class ConnectionInfo:
    id: str
    name: str
    kind: str                          # "builtin" | "custom"
    domain: str
    subject: str                       # "an automobile dealership" (prompts use the profile's)
    description: str
    color: str
    features: list[str] = field(default_factory=list)
    database: str = ""                 # database name only
    server: str = ""                   # host:port only
    writes_enabled: bool = True
    connected: bool = False

    def public(self) -> dict[str, Any]:
        """What the API returns: no credentials, and no host either."""
        out = asdict(self)
        out.pop("server", None)
        return out


@dataclass
class _Entry:
    info: ConnectionInfo
    read_url: URL
    write_url: URL | None


# ---------------------------------------------------------------------------
# Encryption key for stored custom URIs
# ---------------------------------------------------------------------------
def _fernet() -> Fernet:
    """
    FERNET_KEY from .env when it is a valid key; otherwise a key generated
    once and kept next to the app store (backend/data/, git-ignored).
    """
    configured = os.environ.get("FERNET_KEY", "").strip()
    if configured:
        try:
            return Fernet(configured.encode())
        except ValueError:
            pass                       # placeholder / malformed: fall back
    key_file = _db_path().parent / "fernet.key"
    if not key_file.exists():
        key_file.write_bytes(Fernet.generate_key())
    return Fernet(key_file.read_bytes().strip())


# ---------------------------------------------------------------------------
# URL helpers
# ---------------------------------------------------------------------------
_POSTGRES_DRIVERS = {"postgres", "postgresql", "postgresql+psycopg2"}


def _parse_postgres_url(raw: str, label: str) -> URL:
    raw = (raw or "").strip()
    if raw.startswith("postgres://"):
        raw = "postgresql://" + raw[len("postgres://"):]
    try:
        url = make_url(raw)
    except ArgumentError:
        raise InvalidConnectionRequest(f"The {label} is not a valid database URI.")
    if url.drivername not in _POSTGRES_DRIVERS:
        raise InvalidConnectionRequest(
            f"The {label} must be a PostgreSQL URI (postgresql://user:password@host:5432/database)."
        )
    if not url.host or not url.database:
        raise InvalidConnectionRequest(f"The {label} needs a host and a database name.")
    return url.set(drivername="postgresql+psycopg2")


def _server(url: URL) -> str:
    return f"{url.host}:{url.port or 5432}"


def _slug(name: str) -> str:
    base = re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")[:24] or "db"
    return f"{base}-{secrets.token_hex(2)}"


# ---------------------------------------------------------------------------
# Registry
# ---------------------------------------------------------------------------
class ConnectionRegistry:
    def __init__(self) -> None:
        self._lock = threading.RLock()
        self._conn = _connect()
        self._fernet = _fernet()
        self._managers: dict[str, tuple[ConnectionManager, float]] = {}
        with self._conn:
            self._conn.execute("""
                CREATE TABLE IF NOT EXISTS connections (
                    id            TEXT PRIMARY KEY,
                    kind          TEXT NOT NULL,          -- builtin | custom
                    name          TEXT NOT NULL,
                    read_url      BLOB,                   -- Fernet-encrypted (custom only)
                    write_url     BLOB,                   -- Fernet-encrypted (custom only)
                    allow_writes  INTEGER NOT NULL DEFAULT 0,
                    connected     INTEGER NOT NULL DEFAULT 0,
                    created_at    TEXT NOT NULL
                )
            """)
            # Per-user connected lists, and owners of databases added by URI
            self._conn.execute("""
                CREATE TABLE IF NOT EXISTS user_connections (
                    user_id       INTEGER NOT NULL,
                    connection_id TEXT NOT NULL,
                    PRIMARY KEY (user_id, connection_id)
                )
            """)
            cols = {r[1] for r in self._conn.execute("PRAGMA table_info(connections)")}
            if "owner_id" not in cols:
                self._conn.execute("ALTER TABLE connections ADD COLUMN owner_id INTEGER")
            # First run: the original dealership database starts connected
            if not self._conn.execute("SELECT 1 FROM connections LIMIT 1").fetchone():
                self._conn.execute(
                    "INSERT INTO connections (id, kind, name, connected, created_at) VALUES (?, 'builtin', ?, 1, ?)",
                    (DEFAULT_CONNECTION_ID, "Car dealership", _now()),
                )

    # ---- loading -----------------------------------------------------------
    def _builtins(self) -> dict[str, _Entry]:
        read_env, write_env = os.environ.get("DATABASE_URL_READ"), os.environ.get("DATABASE_URL_WRITE")
        if not read_env or not write_env:
            raise RuntimeError("DATABASE_URL_READ and DATABASE_URL_WRITE must be set in .env")
        read_base, write_base = make_url(read_env), make_url(write_env)
        out: dict[str, _Entry] = {}
        for spec in json.loads(BUILTIN_FILE.read_text(encoding="utf-8"))["connections"]:
            read_url = read_base.set(database=spec["database"])
            info = ConnectionInfo(
                id=spec["id"], name=spec["name"], kind="builtin", domain=spec["domain"],
                subject=spec.get("subject", "an organisation"),
                description=spec["description"], color=spec.get("color", "blue"),
                features=list(spec.get("features", [])), database=spec["database"],
                server=_server(read_url), writes_enabled=True,
            )
            out[spec["id"]] = _Entry(info, read_url, write_base.set(database=spec["database"]))
        return out

    def _rows(self) -> dict[str, tuple]:
        rows = self._conn.execute(
            "SELECT id, kind, name, read_url, write_url, allow_writes, connected, owner_id FROM connections"
        ).fetchall()
        return {r[0]: r for r in rows}

    def _connected_ids(self, user_id: int | None) -> set[str]:
        if user_id is None:
            return {r[0] for r in self._conn.execute("SELECT id FROM connections WHERE connected = 1")}
        return {r[0] for r in self._conn.execute(
            "SELECT connection_id FROM user_connections WHERE user_id = ?", (user_id,))}

    def _in_use(self, cid: str) -> bool:
        """Connected by anyone (any user, or the user-less legacy flag)."""
        return bool(
            self._conn.execute("SELECT 1 FROM user_connections WHERE connection_id = ? LIMIT 1", (cid,)).fetchone()
            or self._conn.execute("SELECT 1 FROM connections WHERE id = ? AND connected = 1", (cid,)).fetchone()
        )

    def _decrypt(self, blob: bytes | None) -> str | None:
        if blob is None:
            return None
        try:
            return self._fernet.decrypt(blob).decode()
        except InvalidToken:
            raise ConnectionFailed(
                "This database's saved address can't be decrypted (the encryption key changed). "
                "Remove it and add it again."
            )

    def _entries(self, user_id: int | None = None) -> dict[str, _Entry]:
        """Every connection `user_id` may see, with `connected` for that user."""
        entries = self._builtins()
        rows = self._rows()
        connected_ids = self._connected_ids(user_id)
        for cid, entry in entries.items():
            entry.info.connected = cid in connected_ids
        for cid, (_, kind, name, r_url, w_url, allow_writes, _flag, owner_id) in rows.items():
            if kind != "custom":
                continue
            if user_id is not None and owner_id != user_id:
                continue                                  # someone else's private database
            try:
                read_url = make_url(self._decrypt(r_url))
                write_raw = self._decrypt(w_url)
            except ConnectionFailed:
                read_url, write_raw = None, None
            write_url = make_url(write_raw) if write_raw else (read_url if allow_writes else None)
            info = ConnectionInfo(
                id=cid, name=name, kind="custom", domain="custom",
                subject="the organisation that owns this database",
                description="Connected by URI.", color="slate",
                database=read_url.database if read_url else "",
                server=_server(read_url) if read_url else "",
                writes_enabled=write_url is not None, connected=cid in connected_ids,
            )
            entries[cid] = _Entry(info, read_url, write_url)       # type: ignore[arg-type]
        return entries

    def _entry(self, cid: str, user_id: int | None = None) -> _Entry:
        entry = self._entries(user_id).get(cid)
        if entry is None:
            raise UnknownConnection(f"There is no database called '{cid}'.")
        if entry.read_url is None:
            self._decrypt(self._rows()[cid][3])       # re-raise the decryption error
        return entry

    # ---- queries -----------------------------------------------------------
    def list(self, user_id: int | None = None) -> list[ConnectionInfo]:
        with self._lock:
            return [e.info for e in self._entries(user_id).values()]

    def get(self, cid: str, user_id: int | None = None) -> ConnectionInfo:
        """`cid` as `user_id` sees it (raises UnknownConnection if they can't)."""
        with self._lock:
            return self._entry(cid, user_id).info

    def _set_connected(self, cid: str, kind: str, name: str, user_id: int | None, on: bool) -> None:
        if user_id is None:
            self._conn.execute(
                "INSERT INTO connections (id, kind, name, connected, created_at) VALUES (?, ?, ?, ?, ?) "
                "ON CONFLICT(id) DO UPDATE SET connected = excluded.connected",
                (cid, kind, name, int(on), _now()),
            )
        elif on:
            self._conn.execute(
                "INSERT OR IGNORE INTO user_connections (user_id, connection_id) VALUES (?, ?)", (user_id, cid))
        else:
            self._conn.execute(
                "DELETE FROM user_connections WHERE user_id = ? AND connection_id = ?", (user_id, cid))
        self._conn.commit()

    # ---- connect / disconnect ---------------------------------------------
    def connect(self, cid: str, user_id: int | None = None) -> ConnectionInfo:
        """Connect `cid` for `user_id` (no-op if already connected). Checks it is reachable."""
        with self._lock:
            entry = self._entry(cid, user_id)
            if entry.info.connected:
                return entry.info
            if len(self._connected_ids(user_id)) >= MAX_CONNECTED:
                raise ConnectionLimitReached(
                    f"{MAX_CONNECTED} databases are already connected. Disconnect one first."
                )
            self._check_reachable(self.manager(cid))
            self._set_connected(cid, entry.info.kind, entry.info.name, user_id, True)
            entry.info.connected = True
            return entry.info

    def disconnect(self, cid: str, user_id: int | None = None) -> ConnectionInfo:
        with self._lock:
            entry = self._entry(cid, user_id)
            self._set_connected(cid, entry.info.kind, entry.info.name, user_id, False)
            if not self._in_use(cid):
                self._close(cid)                   # nobody else is using it
            entry.info.connected = False
            return entry.info

    def add_custom(
        self, name: str, read_url: str, write_url: str | None = None, allow_writes: bool = False,
        user_id: int | None = None,
    ) -> ConnectionInfo:
        """Validate, test and save a database given by URI, and connect it."""
        name = (name or "").strip()
        if not name:
            raise InvalidConnectionRequest("Give the database a name.")
        if len(name) > 60:
            raise InvalidConnectionRequest("Keep the name to 60 characters or fewer.")
        r = _parse_postgres_url(read_url, "database URI")
        w = _parse_postgres_url(write_url, "write URI") if (write_url or "").strip() else None

        with self._lock:
            if len(self._connected_ids(user_id)) >= MAX_CONNECTED:
                raise ConnectionLimitReached(
                    f"{MAX_CONNECTED} databases are already connected. Disconnect one first."
                )
            # Test before saving anything
            probe = ConnectionManager(
                r.render_as_string(hide_password=False),
                (w or r).render_as_string(hide_password=False) if (w or allow_writes) else None,
                application_name="autoinsight_probe",
            )
            try:
                self._check_reachable(probe, check_write=w is not None)
            finally:
                probe.dispose()

            cid = _slug(name)
            enc = lambda u: self._fernet.encrypt(u.render_as_string(hide_password=False).encode())  # noqa: E731
            self._conn.execute(
                "INSERT INTO connections (id, kind, name, read_url, write_url, allow_writes, connected, created_at, owner_id) "
                "VALUES (?, 'custom', ?, ?, ?, ?, ?, ?, ?)",
                (cid, name, enc(r), enc(w) if w else None, int(bool(allow_writes)),
                 int(user_id is None), _now(), user_id),
            )
            if user_id is not None:
                self._conn.execute(
                    "INSERT OR IGNORE INTO user_connections (user_id, connection_id) VALUES (?, ?)", (user_id, cid))
            self._conn.commit()
            return self._entry(cid, user_id).info

    def remove_custom(self, cid: str, user_id: int | None = None) -> None:
        with self._lock:
            entry = self._entry(cid, user_id)          # only its owner can see (and remove) it
            if entry.info.kind != "custom":
                raise InvalidConnectionRequest("Built-in databases can be disconnected but not removed.")
            self._close(cid)
            from app.profiles import forget_profile
            forget_profile(cid, stored=True)
            self._conn.execute("DELETE FROM connections WHERE id = ?", (cid,))
            self._conn.execute("DELETE FROM user_connections WHERE connection_id = ?", (cid,))
            self._conn.commit()

    # ---- engines -----------------------------------------------------------
    def manager(self, cid: str | None = None) -> ConnectionManager:
        """The engines for `cid` (default: the current connection), opened on demand."""
        cid = cid or current_connection_id()
        with self._lock:
            self._close_idle(keep=cid)
            held = self._managers.get(cid)
            if held is None:
                entry = self._entry(cid)
                mgr = ConnectionManager(
                    entry.read_url.render_as_string(hide_password=False),
                    entry.write_url.render_as_string(hide_password=False) if entry.write_url else None,
                    application_name=f"autoinsight_{cid}"[:60],
                )
            else:
                mgr = held[0]
            self._managers[cid] = (mgr, time.monotonic())
            return mgr

    def open_count(self) -> int:
        with self._lock:
            return len(self._managers)

    def _close(self, cid: str) -> None:
        held = self._managers.pop(cid, None)
        if held:
            held[0].dispose()
        # imported here: both modules import this one
        from app.profiles import forget_profile
        from app.services.schema_service import drop_schema_service
        drop_schema_service(cid)
        forget_profile(cid)

    def _close_idle(self, keep: str) -> None:
        cutoff = time.monotonic() - IDLE_TIMEOUT_S
        for cid, (mgr, last) in list(self._managers.items()):
            if cid != keep and last < cutoff:
                mgr.dispose()                       # schema cache kept: reopening is cheap
                del self._managers[cid]

    @staticmethod
    def _check_reachable(mgr: ConnectionManager, check_write: bool = False) -> None:
        try:
            with mgr.read_engine.connect() as c:
                c.execute(text("SELECT 1"))
            if check_write and mgr.writes_enabled:
                with mgr.write_engine.connect() as c:
                    c.execute(text("SELECT 1"))
        except SQLAlchemyError as e:
            # Deliberately generic: driver errors can contain host names and users
            root = str(e.__cause__ or e).lower()
            if "password authentication failed" in root:
                hint = "The username or password was not accepted."
            elif "does not exist" in root:
                hint = "The database does not exist on that server."
            elif "could not connect" in root or "connection refused" in root or "timeout" in root:
                hint = "The server could not be reached."
            else:
                hint = "The connection was refused."
            raise ConnectionFailed(f"Could not connect to the database. {hint}")


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


_registry: ConnectionRegistry | None = None
_registry_lock = threading.Lock()


def get_registry() -> ConnectionRegistry:
    global _registry
    with _registry_lock:
        if _registry is None:
            _registry = ConnectionRegistry()
        return _registry
