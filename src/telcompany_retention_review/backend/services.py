"""Process-wide clients (app service principal identity)."""
from __future__ import annotations

import threading
from functools import lru_cache

from databricks.sdk import WorkspaceClient

from telcompany_core import AuditLog, Lakebase, SalesforceWriter, SnowflakeClient

from .settings import SETTINGS as S

_lock = threading.Lock()


@lru_cache(maxsize=1)
def ws() -> WorkspaceClient:
    return WorkspaceClient()


@lru_cache(maxsize=1)
def lakebase() -> Lakebase:
    return Lakebase(ws(), S.lakebase_endpoint, S.pg_database)


@lru_cache(maxsize=1)
def audit() -> AuditLog:
    return AuditLog(lakebase())


@lru_cache(maxsize=1)
def snowflake() -> SnowflakeClient:
    return SnowflakeClient(ws(), S.warehouse_id, S.catalog, S.sf_schema, user_name="svc_revops_app")


@lru_cache(maxsize=1)
def mock_sf_url() -> str:
    return ws().apps.get(S.mock_sf_app).url.rstrip("/")


def sf_writer() -> SalesforceWriter:
    """New writer per use (cheap); identity = SP telcompany-sf-writer, never the end user."""
    return SalesforceWriter(
        host=ws().config.host,
        base_url=mock_sf_url(),
        writer_client_id=S.writer_client_id,
        writer_client_secret=S.writer_client_secret,
        sf_client_id=S.sf_client_id,
        sf_client_secret=S.sf_client_secret,
        audit=audit(),
    )


@lru_cache(maxsize=1)
def experiment_id() -> str | None:
    try:
        return ws().experiments.get_by_name(S.experiment_path).experiment.experiment_id
    except Exception:
        return None


@lru_cache(maxsize=1)
def workspace_id() -> str:
    try:
        return str(ws().get_workspace_id())
    except Exception:
        return ""
