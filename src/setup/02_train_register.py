# Databricks job task: train the churn model, register in UC (@champion), serve on telcompany-churn.
#
# Features mix both platforms on purpose:
#   Databricks usage features : avg_utilization_pct ... nps_score
#   Snowflake-derived          : days_to_contract_end (contract), max_days_past_due (billing),
#                                pending_disconnect_flag (disconnect orders)
from __future__ import annotations

import time

import mlflow
import pandas as pd
from databricks.sdk import WorkspaceClient
from databricks.sdk.service.serving import (
    EndpointCoreConfigInput,
    ServedEntityInput,
)
from mlflow import MlflowClient
from mlflow.models import infer_signature
from pyspark.sql import SparkSession
from sklearn.ensemble import GradientBoostingClassifier
from sklearn.metrics import roc_auc_score
from sklearn.model_selection import train_test_split

import os, sys  # noqa: E401
sys.path.insert(0, os.path.dirname(os.getcwd()))  # make src/ importable (job tasks run with cwd = this script's folder)

from telcompany_core.jobparams import params

p = params("catalog", "schema", "churn_endpoint", "experiment_path")
CAT, DBX = p["catalog"], p["schema"]
MODEL = f"{CAT}.{DBX}.churn_model"
FEATURES = [
    "avg_utilization_pct", "utilization_trend_pct", "trouble_tickets_90d", "outage_minutes_90d",
    "arpu_change_pct", "competitor_quote_flag", "nps_score",
    "days_to_contract_end", "max_days_past_due", "pending_disconnect_flag",
]

spark = SparkSession.builder.getOrCreate()
w = WorkspaceClient()
mlflow.set_registry_uri("databricks-uc")
mlflow.set_experiment(p["experiment_path"])

df = spark.table(f"`{CAT}`.`{DBX}`.churn_training").toPandas()
X = df[FEATURES].astype("float64")
y = df["churned"].astype(int)
Xtr, Xte, ytr, yte = train_test_split(X, y, test_size=0.2, random_state=7, stratify=y)

with mlflow.start_run(run_name="telcompany-churn-gbt") as run:
    clf = GradientBoostingClassifier(n_estimators=200, max_depth=3, learning_rate=0.05, random_state=7)
    clf.fit(Xtr, ytr)
    auc = roc_auc_score(yte, clf.predict_proba(Xte)[:, 1])
    mlflow.log_params({"n_estimators": 200, "max_depth": 3, "learning_rate": 0.05})
    mlflow.log_metric("test_auc", auc)
    sig = infer_signature(Xtr.head(50), clf.predict_proba(Xtr.head(50)))
    info = mlflow.sklearn.log_model(
        clf, name="model", signature=sig, input_example=Xtr.head(3),
        pyfunc_predict_fn="predict_proba", registered_model_name=MODEL,
    )
    print(f"AUC={auc:.3f} run={run.info.run_id}")

client = MlflowClient()
version = max(int(v.version) for v in client.search_model_versions(f"name='{MODEL}'"))
client.set_registered_model_alias(MODEL, "champion", version)
client.update_registered_model(MODEL, description=(
    "Telcompany churn model (synthetic). Output: [p_retain, p_churn]. "
    f"Features: {', '.join(FEATURES)}."))
print(f"registered {MODEL} v{version} @champion")

# ---------------------------------------------------------------- serving endpoint
ep_name = p["churn_endpoint"]
entity = ServedEntityInput(entity_name=MODEL, entity_version=str(version),
                           workload_size="Small", scale_to_zero_enabled=True)
existing = {e.name for e in w.serving_endpoints.list()}
if ep_name in existing:
    w.serving_endpoints.update_config(name=ep_name, served_entities=[entity])
else:
    w.serving_endpoints.create(name=ep_name, config=EndpointCoreConfigInput(name=ep_name, served_entities=[entity]))

for _ in range(120):  # up to ~40 min
    ep = w.serving_endpoints.get(ep_name)
    ready = ep.state.ready.value if ep.state and ep.state.ready else None
    upd = ep.state.config_update.value if ep.state and ep.state.config_update else None
    if ready == "READY" and upd in (None, "NOT_UPDATING"):
        break
    time.sleep(20)
else:
    raise RuntimeError(f"endpoint {ep_name} not ready")

probe = Xte.head(2).to_dict(orient="records")
out = w.serving_endpoints.query(name=ep_name, dataframe_records=probe)
print("endpoint ready, probe:", out.predictions)
