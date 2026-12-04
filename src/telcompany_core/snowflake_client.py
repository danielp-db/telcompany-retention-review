"""MOCK Snowflake client.

The demo has no real Snowflake account. Contract / billing / disconnect-order tables live
as managed Iceberg tables in `<catalog>.sf_service_team`. This adapter is the ONLY way
the workflow reads them, so swapping in a real Snowflake (Lakehouse Federation catalog,
or the Snowflake connector) is a change confined to this file.

What it emulates, so the operator view looks like Snowflake:
  * Snowflake three-part names in SQL (TELCO_DB.REVOPS.CONTRACT) -> mapped to UC
  * a service role (TELCO_REVOPS_SVC) and warehouse (REVOPS_WH)
  * QUERY_TAG (JSON) carrying run_id + human requester for attribution
  * Snowflake-format query IDs, logged to sf_service_team.query_history
"""
from __future__ import annotations

import json
import re
import secrets
import threading
import time
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any

from databricks.sdk import WorkspaceClient

from .dbsql import run_sql

SF_DATABASE = "TELCO_DB"
SF_SCHEMA = "REVOPS"
SF_ROLE = "TELCO_REVOPS_SVC"
SF_WAREHOUSE = "REVOPS_WH"
SF_ACCOUNT = "telcompany-sandbox.us-east-1"

_NAME_RE = re.compile(rf"\b{SF_DATABASE}\.{SF_SCHEMA}\.([A-Z_]+)\b", re.IGNORECASE)


def snowflake_query_id() -> str:
    """Looks like a Snowflake query id, e.g. 01bd2f3a-0306-7c1e-0000-a1b2c3d4e5f6."""
    h = secrets.token_hex(16)
    return f"01{h[0:6]}-{h[6:10]}-{h[10:14]}-0000-{h[14:26]}"


@dataclass
class SnowflakeResult:
    query_id: str
    name: str
    sql_text: str
    columns: list[str]
    rows: list[dict[str, Any]]
    elapsed_ms: int
    databricks_statement_id: str | None = None
    role: str = SF_ROLE
    warehouse: str = SF_WAREHOUSE
    query_tag: dict[str, Any] = field(default_factory=dict)

    @property
    def row_count(self) -> int:
        return len(self.rows)

    def summary(self) -> dict[str, Any]:
        return {
            "query_id": self.query_id,
            "name": self.name,
            "rows": self.row_count,
            "elapsed_ms": self.elapsed_ms,
            "role": self.role,
            "warehouse": self.warehouse,
        }


class SnowflakeClient:
    def __init__(
        self,
        ws: WorkspaceClient,
        warehouse_id: str,
        catalog: str,
        sf_schema: str,
        user_name: str = "svc_revops",
        log_history: bool = True,
    ):
        self.ws = ws
        self.warehouse_id = warehouse_id
        self.catalog = catalog
        self.sf_schema = sf_schema
        self.user_name = user_name
        self.log_history = log_history

    # ------------------------------------------------------------------
    def translate(self, sql: str) -> str:
        return _NAME_RE.sub(lambda m: f"`{self.catalog}`.`{self.sf_schema}`.{m.group(1).lower()}", sql)

    def execute(
        self,
        sql: str,
        *,
        name: str,
        params: dict[str, Any] | None = None,
        query_tag: dict[str, Any] | None = None,
    ) -> SnowflakeResult:
        qid = snowflake_query_id()
        tag = {"app": "telcompany-retention-review", **(query_tag or {})}
        started = datetime.now(timezone.utc)
        t0 = time.perf_counter()
        cols, rows, statement_id, _ = self._run(self.translate(sql), params or {})
        elapsed = int((time.perf_counter() - t0) * 1000)
        res = SnowflakeResult(
            query_id=qid,
            name=name,
            sql_text=sql.strip(),
            columns=cols,
            rows=rows,
            elapsed_ms=elapsed,
            databricks_statement_id=statement_id,
            query_tag=tag,
        )
        if self.log_history:
            threading.Thread(target=self._log, args=(res, started), daemon=True).start()
        return res

    # ------------------------------------------------------------------
    def _run(self, sql: str, params: dict[str, Any]):
        return run_sql(self.ws, self.warehouse_id, sql, params)

    def _log(self, res: SnowflakeResult, started: datetime) -> None:
        try:
            self._run(
                f"""INSERT INTO `{self.catalog}`.`{self.sf_schema}`.query_history
                    (query_id, query_name, query_text, role_name, warehouse_name, user_name,
                     query_tag, rows_produced, execution_ms, start_time, databricks_statement_id)
                    VALUES (:qid, :qname, :qtext, :role, :wh, :usr, :tag, :rows, :ms,
                            CAST(:st AS TIMESTAMP), :dsid)""",
                {
                    "qid": res.query_id, "qname": res.name, "qtext": res.sql_text,
                    "role": res.role, "wh": res.warehouse, "usr": self.user_name,
                    "tag": json.dumps(res.query_tag), "rows": res.row_count,
                    "ms": res.elapsed_ms, "st": started.strftime("%Y-%m-%d %H:%M:%S"),
                    "dsid": res.databricks_statement_id,
                },
            )
        except Exception:  # history logging must never break a run
            pass

