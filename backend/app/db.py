# database connection manager

from __future__ import annotations

from sqlalchemy import Engine, create_engine


# the connection was added without write access
class WritesDisabled(RuntimeError):
    pass


# holds the two restricted engines of one database
class ConnectionManager:

    def __init__(self, read_url: str, write_url: str | None, *, application_name: str = "autoinsight"):
        self._read_url = read_url
        self._write_url = write_url
        self._app_name = application_name
        self._read_engine: Engine | None = None
        self._write_engine: Engine | None = None

    @property
    def writes_enabled(self) -> bool:
        return self._write_url is not None

    @property
    def read_engine(self) -> Engine:
        if self._read_engine is None:
            self._read_engine = create_engine(
                self._read_url,
                pool_size=3,
                max_overflow=4,
                pool_pre_ping=True,
                pool_recycle=1800,
                connect_args={
                    "options": "-c statement_timeout=30000 -c default_transaction_read_only=on",
                    "application_name": f"{self._app_name}_read"[:63],
                    "connect_timeout": 5,
                },
            )
        return self._read_engine

    @property
    def write_engine(self) -> Engine:
        if self._write_url is None:
            raise WritesDisabled("This database is connected read-only, so data changes are not allowed.")
        if self._write_engine is None:
            self._write_engine = create_engine(
                self._write_url,
                pool_size=2,
                max_overflow=2,
                pool_pre_ping=True,
                pool_recycle=1800,
                connect_args={
                    "options": "-c statement_timeout=30000",
                    "application_name": f"{self._app_name}_write"[:63],
                    "connect_timeout": 5,
                },
            )
        return self._write_engine

    # close all pooled connections
    def dispose(self) -> None:
        if self._read_engine:
            self._read_engine.dispose()
            self._read_engine = None
        if self._write_engine:
            self._write_engine.dispose()
            self._write_engine = None


# the engines of `connection_id`, or of the current connection
def get_connection_manager(connection_id: str | None = None) -> ConnectionManager:
    from app.connections import get_registry

    return get_registry().manager(connection_id)
