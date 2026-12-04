# Databricks job task: Lakebase DDL + seed + Postgres grants (runs as the project owner).
#   workflow_state : rr (runs, step_events, recommendations), audit (sf_write_log, access_log), lg (LangGraph)
#   mock_salesforce: sfdc (sobject_record, api_usage, api_log) + seeded users and 5 open MQOs
from __future__ import annotations

from databricks.sdk import WorkspaceClient

import os, sys  # noqa: E401
sys.path.insert(0, os.path.dirname(os.getcwd()))  # make src/ importable (job tasks run with cwd = this script's folder)

from telcompany_core import Lakebase
from telcompany_core.demo_db import (
    MOCK_SF_DDL, WORKFLOW_DDL, grant_mock_sf_db, grant_workflow_db, seed_mock_sf)
from telcompany_core.jobparams import params

p = params("lakebase_endpoint", "writer_sp_app_id", "retention_app", "mock_sf_app")
w = WorkspaceClient()
retention_sp = w.apps.get(p["retention_app"]).service_principal_client_id
mock_sf_sp = w.apps.get(p["mock_sf_app"]).service_principal_client_id
print({"retention_sp": retention_sp, "mock_sf_sp": mock_sf_sp, "writer_sp": p["writer_sp_app_id"]})

wf = Lakebase(w, p["lakebase_endpoint"], "workflow_state")
with wf.connect() as conn, conn.cursor() as cur:
    cur.execute(WORKFLOW_DDL)
    grant_workflow_db(cur, retention_sp, p["writer_sp_app_id"])
print("workflow_state ready")

sf = Lakebase(w, p["lakebase_endpoint"], "mock_salesforce")
with sf.connect() as conn, conn.cursor() as cur:
    cur.execute(MOCK_SF_DDL)
    seed_mock_sf(cur)
    grant_mock_sf_db(cur, mock_sf_sp)
    cur.execute("SELECT sobject, count(*) FROM sfdc.sobject_record WHERE NOT is_deleted GROUP BY 1")
    print("mock_salesforce ready:", cur.fetchall())
