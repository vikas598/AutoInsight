"""
AutoInsight — Accounts, sessions and roles
==========================================
Users sign up with name, email and password; the first account ever created
becomes the admin, everyone after that an analyst.

  * admin    — everything an analyst can do, plus: approve proposed data
               changes (on any database), see every user's proposals and the
               full audit log, manage users' roles
  * analyst  — ask questions, run analyses, propose data changes (which wait
               for an admin), withdraw their own proposals, add their own
               databases by URI

Storage (the SQLite app store): `users` and `auth_sessions`.
  * Passwords: scrypt (Python standard library) with a per-user random salt;
    compared in constant time. The password itself is never stored or logged.
  * Sessions: a random 256-bit token sent to the browser in an HttpOnly,
    SameSite=Lax cookie; only its SHA-256 is stored, so a leaked app.db can't
    be used to log in. Sessions last SESSION_DAYS and end on logout.
  * Brute force: after MAX_FAILURES wrong passwords for an email, or
    MAX_CLIENT_FAILURES from one address, within FAILURE_WINDOW_S, further
    attempts are refused for a while.

The logged-in user of the current request is available anywhere below the
API layer through `current_user()` (a context variable), e.g. for the audit
log and for tagging chat sessions with their owner.
"""

from __future__ import annotations

import hashlib
import hmac
import os
import re
import secrets
import threading
import time
from contextlib import contextmanager
from contextvars import ContextVar
from dataclasses import asdict, dataclass
from datetime import datetime, timedelta, timezone
from typing import Iterator

from app.services.app_store import _connect

SESSION_COOKIE = "autoinsight_session"
SESSION_DAYS = 7
MAX_FAILURES = 8                 # per email
MAX_CLIENT_FAILURES = 30         # per client address (shared networks)
FAILURE_WINDOW_S = 15 * 60
MIN_PASSWORD = 8
COOKIE_SECURE = os.environ.get("COOKIE_SECURE", "").lower() in ("1", "true", "yes")

_EMAIL = re.compile(r"^[^@\s]{1,64}@[^@\s]{1,255}\.[^@\s]{2,}$")
# scrypt cost: ~16 MB, a few tens of ms per hash
_SCRYPT = {"n": 2 ** 14, "r": 8, "p": 1, "maxmem": 64 * 1024 * 1024, "dklen": 32}


class AuthError(Exception):
    """The message is safe to show the user."""

    def __init__(self, message: str, status: int = 400):
        super().__init__(message)
        self.status = status


@dataclass
class User:
    id: int
    email: str
    name: str
    role: str                          # "admin" | "analyst"
    created_at: str

    @property
    def is_admin(self) -> bool:
        return self.role == "admin"

    def public(self) -> dict:
        return asdict(self)


_current: ContextVar[User | None] = ContextVar("autoinsight_user", default=None)


def current_user() -> User | None:
    """The logged-in user of the current request (None in scripts and tests)."""
    return _current.get()


@contextmanager
def as_user(user: User | None) -> Iterator[None]:
    token = _current.set(user)
    try:
        yield
    finally:
        _current.reset(token)


# The person whose chat session is running. Usually the logged-in user, but
# when an admin approves someone else's proposal the graph resumes the
# analyst's session: the admin is the current user, the analyst its owner.
_session_owner: ContextVar[str | None] = ContextVar("autoinsight_session_owner", default=None)


def session_owner() -> str | None:
    """Email of the owner of the chat session being run, if any."""
    return _session_owner.get()


@contextmanager
def as_session_owner(email: str | None) -> Iterator[None]:
    token = _session_owner.set(email)
    try:
        yield
    finally:
        _session_owner.reset(token)


# ---------------------------------------------------------------------------
# Password hashing
# ---------------------------------------------------------------------------
def hash_password(password: str) -> str:
    salt = secrets.token_bytes(16)
    digest = hashlib.scrypt(password.encode(), salt=salt, **_SCRYPT)
    return f"scrypt${_SCRYPT['n']}${salt.hex()}${digest.hex()}"


def verify_password(password: str, stored: str) -> bool:
    try:
        scheme, n, salt_hex, digest_hex = stored.split("$")
        if scheme != "scrypt":
            return False
        params = dict(_SCRYPT, n=int(n))
        digest = hashlib.scrypt(password.encode(), salt=bytes.fromhex(salt_hex), **params)
        return hmac.compare_digest(digest.hex(), digest_hex)
    except Exception:
        return False


# A real hash to verify against when the email is unknown, so a login attempt
# takes the same time whether or not the account exists
_DUMMY_HASH = hash_password(secrets.token_urlsafe(12))


def _token_hash(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def _now() -> datetime:
    return datetime.now(timezone.utc)


# ---------------------------------------------------------------------------
# Store
# ---------------------------------------------------------------------------
class AuthStore:
    def __init__(self) -> None:
        self._conn = _connect()
        self._lock = threading.RLock()
        self._failures: dict[str, list[float]] = {}
        with self._lock, self._conn:
            self._conn.execute("""
                CREATE TABLE IF NOT EXISTS users (
                    id            INTEGER PRIMARY KEY AUTOINCREMENT,
                    email         TEXT NOT NULL UNIQUE,      -- stored lowercase
                    name          TEXT NOT NULL,
                    password_hash TEXT NOT NULL,
                    role          TEXT NOT NULL CHECK (role IN ('admin', 'analyst')),
                    created_at    TEXT NOT NULL,
                    last_login_at TEXT
                )
            """)
            self._conn.execute("""
                CREATE TABLE IF NOT EXISTS auth_sessions (
                    token_hash  TEXT PRIMARY KEY,
                    user_id     INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
                    created_at  TEXT NOT NULL,
                    expires_at  TEXT NOT NULL
                )
            """)

    # ---- helpers -----------------------------------------------------------
    @staticmethod
    def _user(row) -> User:
        return User(id=row[0], email=row[1], name=row[2], role=row[3], created_at=row[4])

    def _too_many(self, *keys: str) -> bool:
        cutoff = time.monotonic() - FAILURE_WINDOW_S
        for key in keys:
            recent = [t for t in self._failures.get(key, []) if t > cutoff]
            self._failures[key] = recent
            limit = MAX_CLIENT_FAILURES if key.startswith("client:") else MAX_FAILURES
            if len(recent) >= limit:
                return True
        return False

    def _fail(self, *keys: str) -> None:
        for key in keys:
            self._failures.setdefault(key, []).append(time.monotonic())

    # ---- accounts ----------------------------------------------------------
    def sign_up(self, name: str, email: str, password: str) -> User:
        name = re.sub(r"\s+", " ", name or "").strip()
        email = (email or "").strip().lower()
        if not name or len(name) > 80:
            raise AuthError("Enter your name (up to 80 characters).")
        if not _EMAIL.match(email):
            raise AuthError("Enter a valid email address.")
        if len(password or "") < MIN_PASSWORD:
            raise AuthError(f"Use a password of at least {MIN_PASSWORD} characters.")
        if len(password) > 256:
            raise AuthError("That password is too long.")
        if password.lower() in (email, email.split("@")[0], name.lower()):
            raise AuthError("Choose a password that isn't your name or email.")

        password_hash = hash_password(password)
        with self._lock, self._conn:
            if self._conn.execute("SELECT 1 FROM users WHERE email = ?", (email,)).fetchone():
                raise AuthError("An account with this email already exists. Log in instead.", 409)
            first = self._conn.execute("SELECT COUNT(*) FROM users").fetchone()[0] == 0
            cur = self._conn.execute(
                "INSERT INTO users (email, name, password_hash, role, created_at) VALUES (?, ?, ?, ?, ?)",
                (email, name, password_hash, "admin" if first else "analyst", _now().isoformat()),
            )
            return self.get(cur.lastrowid)            # type: ignore[arg-type]

    def authenticate(self, email: str, password: str, client: str = "") -> User:
        email = (email or "").strip().lower()
        keys = (f"email:{email}", f"client:{client}") if client else (f"email:{email}",)
        with self._lock:
            if self._too_many(*keys):
                raise AuthError("Too many failed attempts. Wait a few minutes and try again.", 429)
            row = self._conn.execute(
                "SELECT id, email, name, role, created_at, password_hash FROM users WHERE email = ?", (email,)
            ).fetchone()
        ok = verify_password(password or "", row[5] if row else _DUMMY_HASH) and row is not None
        with self._lock:
            if not ok:
                self._fail(*keys)
                raise AuthError("That email and password don't match an account.", 401)
            self._failures.pop(f"email:{email}", None)
            with self._conn:
                self._conn.execute("UPDATE users SET last_login_at = ? WHERE id = ?", (_now().isoformat(), row[0]))
        return self._user(row)

    def get(self, user_id: int) -> User | None:
        with self._lock:
            row = self._conn.execute(
                "SELECT id, email, name, role, created_at FROM users WHERE id = ?", (user_id,)
            ).fetchone()
        return self._user(row) if row else None

    def list_users(self) -> list[dict]:
        with self._lock:
            rows = self._conn.execute(
                "SELECT id, email, name, role, created_at, last_login_at FROM users ORDER BY id"
            ).fetchall()
        return [{**self._user(r).public(), "last_login_at": r[5]} for r in rows]

    def set_role(self, user_id: int, role: str, acting: User) -> User:
        if role not in ("admin", "analyst"):
            raise AuthError("Role must be 'admin' or 'analyst'.")
        with self._lock, self._conn:
            target = self.get(user_id)
            if target is None:
                raise AuthError("No such user.", 404)
            if target.role == "admin" and role == "analyst":
                admins = self._conn.execute("SELECT COUNT(*) FROM users WHERE role = 'admin'").fetchone()[0]
                if admins <= 1:
                    raise AuthError("There must always be at least one admin.", 409)
            # Open sessions pick up the new role on their next request (read per request)
            self._conn.execute("UPDATE users SET role = ? WHERE id = ?", (role, user_id))
            return self.get(user_id)                  # type: ignore[return-value]

    # ---- sessions ----------------------------------------------------------
    def create_session(self, user: User) -> str:
        token = secrets.token_urlsafe(32)
        now = _now()
        with self._lock, self._conn:
            self._conn.execute(
                "INSERT INTO auth_sessions (token_hash, user_id, created_at, expires_at) VALUES (?, ?, ?, ?)",
                (_token_hash(token), user.id, now.isoformat(), (now + timedelta(days=SESSION_DAYS)).isoformat()),
            )
            # Housekeeping: drop expired sessions
            self._conn.execute("DELETE FROM auth_sessions WHERE expires_at < ?", (now.isoformat(),))
        return token

    def user_for_token(self, token: str | None) -> User | None:
        if not token:
            return None
        with self._lock:
            row = self._conn.execute(
                "SELECT u.id, u.email, u.name, u.role, u.created_at, s.expires_at "
                "FROM auth_sessions s JOIN users u ON u.id = s.user_id WHERE s.token_hash = ?",
                (_token_hash(token),),
            ).fetchone()
        if not row or row[5] < _now().isoformat():
            return None
        return self._user(row)

    def end_session(self, token: str | None) -> None:
        if token:
            with self._lock, self._conn:
                self._conn.execute("DELETE FROM auth_sessions WHERE token_hash = ?", (_token_hash(token),))


_store: AuthStore | None = None
_store_lock = threading.Lock()


def get_auth_store() -> AuthStore:
    global _store
    with _store_lock:
        if _store is None:
            _store = AuthStore()
        return _store
