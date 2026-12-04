# Databricks job task: least-privilege grants for the two app SPs and the writer SP.
from __future__ import annotations

from databricks.sdk import WorkspaceClient
from databricks.sdk.service.ml import ExperimentAccessControlRequest, ExperimentPermissionLevel
from databricks.sdk.service.serving import (
    ServingEndpointAccessControlRequest, ServingEndpointPermissionLevel)
from pyspark.sql import SparkSession

import os, sys  # noqa: E401
sys.path.insert(0, os.path.dirname(os.getcwd()))  # make src/ importable (job tasks run with cwd = this script's folder)

from telcompany_core.jobparams import params

p = params("catalog", "schema", "sf_schema", "churn_endpoint", "writer_sp_app_id",
           "retention_app", "experiment_path")
CAT, DBX, SF = p["catalog"], p["schema"], p["sf_schema"]
spark = SparkSession.builder.getOrCreate()
w = WorkspaceClient()
app_sp = w.apps.get(p["retention_app"]).service_principal_client_id
writer = p["writer_sp_app_id"]

sql = [
    # Retention Review app SP: read both "platforms", log mock Snowflake query history, read policy index.
    f"GRANT USE CATALOG ON CATALOG `{CAT}` TO `{app_sp}`",
    f"GRANT USE SCHEMA, SELECT ON SCHEMA `{CAT}`.`{DBX}` TO `{app_sp}`",
    f"GRANT USE SCHEMA, SELECT ON SCHEMA `{CAT}`.`{SF}` TO `{app_sp}`",
    f"GRANT MODIFY ON TABLE `{CAT}`.`{SF}`.query_history TO `{app_sp}`",
    # Writer SP (scheduled job): only the prospect candidates it turns into MQOs.
    f"GRANT USE CATALOG ON CATALOG `{CAT}` TO `{writer}`",
    f"GRANT USE SCHEMA ON SCHEMA `{CAT}`.`{DBX}` TO `{writer}`",
    f"GRANT SELECT ON TABLE `{CAT}`.`{DBX}`.mqo_prospect_candidates TO `{writer}`",
]
for s in sql:
    spark.sql(s)
    print("ok:", s)

ep = w.serving_endpoints.get(p["churn_endpoint"])
w.serving_endpoints.update_permissions(ep.id, access_control_list=[
    ServingEndpointAccessControlRequest(service_principal_name=app_sp,
                                        permission_level=ServingEndpointPermissionLevel.CAN_QUERY)])
print("endpoint CAN_QUERY ->", app_sp)

exp = w.experiments.get_by_name(p["experiment_path"]).experiment
for sp in (app_sp, writer):
    w.experiments.update_permissions(exp.experiment_id, access_control_list=[
        ExperimentAccessControlRequest(service_principal_name=sp,
                                       permission_level=ExperimentPermissionLevel.CAN_EDIT)])
print("experiment CAN_EDIT ->", app_sp, writer)
