"""Lakebase connection pool (copy of src/telcompany_core/lakebase.py, kept here so this app is self-contained)."""
from __future__ import annotations

import threading
import time
from contextlib import contextmanager
from typing import Iterator

import psycopg
from databricks.sdk import WorkspaceClient
from psycopg_pool import ConnectionPool

_TOKEN_TTL_S = 45 * 60  # Lakebase tokens last 1h; refresh early.


class Lakebase:
    """Connect to a Lakebase Autoscaling endpoint as the caller's Databricks identity.

    `endpoint` is the full resource path, e.g.
    projects/telcompany-service-team/branches/production/endpoints/primary
    """

    def __init__(self, ws: WorkspaceClient, endpoint: str, database: str):
        self.ws = ws
        self.endpoint = endpoint
        self.database = database
        self._lock = threading.Lock()
        self._token: str | None = None
        self._token_ts = 0.0
        self._host: str | None = None
        self._user: str | None = None
        self._pool: ConnectionPool | None = None

    # -- credentials -----------------------------------------------------
    @property
    def host(self) -> str:
        if self._host is None:
            ep = self.ws.postgres.get_endpoint(name=self.endpoint)
            self._host = ep.status.hosts.host  # type: ignore[union-attr]
        return self._host

    @property
    def user(self) -> str:
        if self._user is None:
            me = self.ws.current_user.me()
            # Service principals log in with their application id.
            self._user = me.user_name or me.application_id  # type: ignore[assignment]
        return self._user  # type: ignore[return-value]

    def token(self) -> str:
        with self._lock:
            if self._token is None or time.time() - self._token_ts > _TOKEN_TTL_S:
                cred = self.ws.postgres.generate_database_credential(endpoint=self.endpoint)
                self._token = cred.token
                self._token_ts = time.time()
            return self._token  # type: ignore[return-value]

    def conninfo(self) -> str:
        return f"host={self.host} dbname={self.database} user={self.user} sslmode=require"

    # -- connections -----------------------------------------------------
    @contextmanager
    def connect(self, autocommit: bool = True) -> Iterator[psycopg.Connection]:
        """Short-lived connection (fresh token each time it is needed)."""
        with self._connect_retry(autocommit) as conn:
            yield conn

    @contextmanager
    def _connect_retry(self, autocommit: bool) -> Iterator[psycopg.Connection]:
        last: Exception | None = None
        for attempt in range(4):  # compute may be waking from scale-to-zero
            try:
                conn = psycopg.connect(self.conninfo(), password=self.token(), autocommit=autocommit,
                                       connect_timeout=15)
                break
            except psycopg.OperationalError as e:
                last = e
                time.sleep(1.5 * (attempt + 1))
        else:
            raise last  # type: ignore[misc]
        try:
            yield conn
        finally:
            conn.close()

    def pool(self, max_size: int = 8) -> ConnectionPool:
        """Shared pool (used by the LangGraph checkpointer). Password injected per new connection."""
        if self._pool is None:
            lb = self

            class _OAuthConnection(psycopg.Connection):  # type: ignore[type-arg]
                @classmethod
                def connect(cls, conninfo: str = "", **kwargs):  # type: ignore[override]
                    kwargs["password"] = lb.token()
                    return super().connect(conninfo, **kwargs)

            self._pool = ConnectionPool(
                conninfo=self.conninfo(),
                connection_class=_OAuthConnection,
                kwargs={"autocommit": True, "prepare_threshold": 0},
                min_size=1,
                max_size=max_size,
                max_lifetime=_TOKEN_TTL_S,
                check=ConnectionPool.check_connection,
                open=True,
            )
        return self._pool
