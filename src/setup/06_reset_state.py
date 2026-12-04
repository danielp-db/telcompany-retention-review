# Databricks job task: reset the demo to a clean state (keeps model, endpoint, index, apps).
from __future__ import annotations

from databricks.sdk import WorkspaceClient
from pyspark.sql import SparkSession

import os, sys  # noqa: E401
sys.path.insert(0, os.path.dirname(os.getcwd()))  # make src/ importable (job tasks run with cwd = this script's folder)

from telcompany_core import Lakebase
from telcompany_core.demo_db import seed_mock_sf
from telcompany_core.jobparams import params

p = params("catalog", "sf_schema", "lakebase_endpoint")
w = WorkspaceClient()
spark = SparkSession.builder.getOrCreate()

wf = Lakebase(w, p["lakebase_endpoint"], "workflow_state")
with wf.connect() as conn, conn.cursor() as cur:
    cur.execute("TRUNCATE rr.runs, rr.step_events, rr.recommendations, audit.sf_write_log, audit.access_log")
    cur.execute("SELECT tablename FROM pg_tables WHERE schemaname = 'lg'")
    for (t,) in cur.fetchall():
        if t != "checkpoint_migrations":
            cur.execute(f'TRUNCATE lg."{t}"')
print("workflow_state cleared")

sf = Lakebase(w, p["lakebase_endpoint"], "mock_salesforce")
with sf.connect() as conn, conn.cursor() as cur:
    cur.execute("DELETE FROM sfdc.sobject_record WHERE sobject IN ('Task', 'MQO__c')")
    cur.execute("TRUNCATE sfdc.api_usage, sfdc.api_log, sfdc.lock_sim")
    seed_mock_sf(cur)
print("mock salesforce reset (5 open MQOs re-seeded)")

spark.sql(f"TRUNCATE TABLE `{p['catalog']}`.`{p['sf_schema']}`.query_history")
print("query_history cleared")
