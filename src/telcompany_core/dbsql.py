"""Run SQL on a Databricks SQL warehouse via the Statement Execution API."""
from __future__ import annotations

import time
from typing import Any

from databricks.sdk import WorkspaceClient
from databricks.sdk.service.sql import (
    Disposition, Format, StatementParameterListItem, StatementState)

_CASTS = {
    "INT": int, "LONG": int, "SHORT": int, "BYTE": int, "BIGINT": int,
    "DOUBLE": float, "FLOAT": float, "DECIMAL": float,
    "BOOLEAN": lambda v: v in (True, "true", "True", "1"),
}


def _ptype(v: Any) -> str:
    if isinstance(v, bool):
        return "BOOLEAN"
    if isinstance(v, int):
        return "BIGINT"
    if isinstance(v, float):
        return "DOUBLE"
    return "STRING"


def run_sql(ws: WorkspaceClient, warehouse_id: str, sql: str, params: dict[str, Any] | None = None):
    """-> (columns, rows as dicts, statement_id, elapsed_ms)."""
    t0 = time.perf_counter()
    plist = [StatementParameterListItem(name=k, value=None if v is None else str(v), type=_ptype(v))
             for k, v in (params or {}).items()]
    stmt = ws.statement_execution.execute_statement(
        warehouse_id=warehouse_id, statement=sql, parameters=plist or None, wait_timeout="50s",
        format=Format.JSON_ARRAY, disposition=Disposition.INLINE)
    while stmt.status and stmt.status.state in (StatementState.PENDING, StatementState.RUNNING):
        time.sleep(0.5)
        stmt = ws.statement_execution.get_statement(stmt.statement_id)
    if stmt.status.state != StatementState.SUCCEEDED:
        err = stmt.status.error.message if stmt.status.error else stmt.status.state
        raise RuntimeError(f"SQL failed: {err}")
    schema = stmt.manifest.schema.columns if stmt.manifest and stmt.manifest.schema else []
    cols = [c.name for c in schema]
    types = [(c.type_name.value if c.type_name else "STRING") for c in schema]
    data: list[list[Any]] = []
    res = stmt.result
    while res is not None:
        data.extend(res.data_array or [])
        if res.next_chunk_index is None:
            break
        res = ws.statement_execution.get_statement_result_chunk_n(stmt.statement_id, res.next_chunk_index)
    rows = []
    for r in data:
        d = {}
        for c, t, v in zip(cols, types, r):
            cast = _CASTS.get(t)
            d[c] = cast(v) if (cast and v is not None) else v
        rows.append(d)
    return cols, rows, stmt.statement_id, int((time.perf_counter() - t0) * 1000)
