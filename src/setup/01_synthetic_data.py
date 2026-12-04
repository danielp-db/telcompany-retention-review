# Databricks job task: synthetic Telcompany data (no real customer data of any kind).
#
# MOCK SNOWFLAKE  (<catalog>.sf_service_team, managed Iceberg):
#   account, circuit, contract, billing, disconnect_order   (+ query_history, Delta)
# DATABRICKS      (<catalog>.service_team, Delta):
#   usage_features (monthly history), usage_features_latest (feature snapshot read by scoring),
#   churn_training (labelled history), mqo_prospect_candidates (scheduled job input)
#
# Planted signals
#   MID_MARKET, contracts ending <= 90d : clean; ~15-20 at-risk accounts, several need >15% offers.
#   ENTERPRISE, contracts ending <= 90d : usage_features_latest has a DUPLICATE (account,circuit)
#                                         row and features dated AFTER the as-of date -> gate fails.
# All dates are relative to the run date, so the Reset job keeps the "next 90 days" story fresh.
from __future__ import annotations

from datetime import date, timedelta

import numpy as np
import pandas as pd
from pyspark.sql import SparkSession

import os, sys  # noqa: E401
sys.path.insert(0, os.path.dirname(os.getcwd()))  # make src/ importable (job tasks run with cwd = this script's folder)

from telcompany_core.jobparams import params

p = params("catalog", "schema", "sf_schema")
CAT, DBX, SF = p["catalog"], p["schema"], p["sf_schema"]
spark = SparkSession.builder.getOrCreate()
rng = np.random.default_rng(42)
TODAY = date.today()

FEATURES = [
    "avg_utilization_pct", "utilization_trend_pct", "trouble_tickets_90d", "outage_minutes_90d",
    "arpu_change_pct", "competitor_quote_flag", "nps_score",
]

# ------------------------------------------------------------------ owners
OWNERS = [
    ("005Dn00000TcOw1AAF", "Jordan Reyes"), ("005Dn00000TcOw2AAF", "Priya Natarajan"),
    ("005Dn00000TcOw3AAF", "Marcus Bell"), ("005Dn00000TcOw4AAF", "Elena Ortiz"),
    ("005Dn00000TcOw5AAF", "Sam Whitaker"), ("005Dn00000TcOw6AAF", "Aisha Karim"),
    ("005Dn00000TcOw7AAF", "Diego Fuentes"), ("005Dn00000TcOw8AAF", "Hannah Cho"),
    ("005Dn00000TcOw9AAF", "Victor Lang"), ("005Dn00000TcOwAAAV", "Grace Mensah"),
]
PREFIX = ["North", "Blue", "Iron", "Summit", "Harbor", "Prairie", "Cedar", "Granite", "Silver",
          "Pioneer", "Lakeside", "Redwood", "Beacon", "Keystone", "Frontier", "Atlas", "Copper",
          "Meridian", "Evergreen", "Canyon", "Orchard", "Riverbend", "Sterling", "Highland"]
SUFFIX = ["Logistics", "Health Partners", "Manufacturing", "Credit Union", "Foods", "Energy",
          "Retail Group", "Engineering", "Hospitality", "Insurance", "Freight", "Clinics",
          "Building Supply", "Media", "Biotech", "Auto Group", "Packaging", "Schools", "Labs"]
PRODUCTS = [("Dedicated Internet", 900), ("Ethernet Private Line", 1400), ("MPLS VPN", 1100),
            ("SD-WAN", 650), ("Wavelength", 3200), ("Business Fiber", 420)]
REGIONS = ["Northeast", "Southeast", "Central", "Southwest", "West"]


def seg_counts():
    return [("SMB", 170), ("MID_MARKET", 140), ("ENTERPRISE", 90)]


# ------------------------------------------------------------------ accounts
rows = []
n = 0
for seg, cnt in seg_counts():
    for _ in range(cnt):
        n += 1
        owner = OWNERS[n % len(OWNERS)]
        rows.append({
            "account_id": f"TC-A-{n:05d}",
            "account_name": f"{PREFIX[rng.integers(len(PREFIX))]} {SUFFIX[rng.integers(len(SUFFIX))]}",
            "segment": seg,
            "region": REGIONS[rng.integers(len(REGIONS))],
            "owner_sf_id": owner[0],
            "owner_name": owner[1],
            "sf_account_id": f"001Dn0000{n:09d}",
            "created_date": TODAY - timedelta(days=int(rng.integers(700, 4000))),
        })
account = pd.DataFrame(rows)
# Latent churn propensity per account (drives every downstream signal).
account["latent_risk"] = rng.beta(2.0, 4.5, len(account))

# ------------------------------------------------------------------ contracts
def end_offset(seg: str) -> int:
    near = {"SMB": 0.22, "MID_MARKET": 0.30, "ENTERPRISE": 0.12}[seg]
    return int(rng.integers(5, 90)) if rng.random() < near else int(rng.integers(95, 900))


crow = []
for a in account.itertuples():
    term = int(rng.choice([12, 24, 36], p=[0.3, 0.4, 0.3]))
    end = TODAY + timedelta(days=end_offset(a.segment))
    crow.append({
        "contract_id": f"TC-K-{a.account_id[-5:]}",
        "account_id": a.account_id,
        "start_date": end - timedelta(days=term * 30),
        "end_date": end,
        "term_months": term,
        "auto_renew": bool(rng.random() < 0.35),
        "current_discount_pct": float(np.round(rng.choice([0, 0, 3, 5, 8, 10]), 1)),
        "contract_status": "Active",
    })
contract = pd.DataFrame(crow)

# Make sure mid-market has a healthy at-risk cohort ending in the window, and push risk up
# for a handful so the drafting agent has reasons for >15% offers.
_ca = contract.merge(account, on="account_id")
mm_near = _ca[(_ca.segment == "MID_MARKET") & (_ca.end_date <= TODAY + timedelta(days=90))]["account_id"].tolist()
hot = set(mm_near[: max(14, len(mm_near) // 2)])
account.loc[account.account_id.isin(hot), "latent_risk"] = rng.uniform(0.55, 0.92, account.account_id.isin(hot).sum())

# ENTERPRISE: guarantee >= 6 near-term contracts (they carry the planted defects).
ent_ids = account.query("segment == 'ENTERPRISE'").account_id.tolist()
ent_near = contract[contract.account_id.isin(ent_ids) & (contract.end_date <= TODAY + timedelta(days=90))]
need = 6 - len(ent_near)
if need > 0:
    pick = [x for x in ent_ids if x not in set(ent_near.account_id)][:need]
    contract.loc[contract.account_id.isin(pick), "end_date"] = [TODAY + timedelta(days=int(d)) for d in rng.integers(20, 85, len(pick))]

# ------------------------------------------------------------------ circuits
circ = []
k = 0
for a in account.itertuples():
    lo, hi = {"SMB": (1, 3), "MID_MARKET": (2, 5), "ENTERPRISE": (3, 7)}[a.segment]
    for _ in range(int(rng.integers(lo, hi))):
        k += 1
        prod, base = PRODUCTS[rng.integers(len(PRODUCTS))]
        bw = int(rng.choice([100, 250, 500, 1000, 10000]))
        circ.append({
            "circuit_id": f"TC-C-{k:06d}",
            "account_id": a.account_id,
            "product": prod,
            "bandwidth_mbps": bw,
            "mrc": float(np.round(base * (1 + np.log10(bw) / 4) * rng.uniform(0.8, 1.2), 2)),
            "install_date": TODAY - timedelta(days=int(rng.integers(200, 2500))),
            "circuit_status": "In Service",
            "site_city": rng.choice(["Dallas", "Atlanta", "Chicago", "Denver", "Phoenix", "Columbus",
                                     "Charlotte", "Tampa", "Kansas City", "Sacramento"]),
        })
circuit = pd.DataFrame(circ)
contract = contract.merge(circuit.groupby("account_id").mrc.sum().rename("mrc_total").round(2).reset_index(),
                          on="account_id")

# ------------------------------------------------------------------ billing (12 months)
bill = []
risk = account.set_index("account_id")["latent_risk"]
mrc_by_acct = contract.set_index("account_id")["mrc_total"]
for acct, r in risk.items():
    for m in range(12, 0, -1):
        inv_month = (TODAY.replace(day=1) - pd.DateOffset(months=m)).date()
        late = rng.random() < (0.05 + 0.5 * r ** 2) and m <= 4
        dpd = int(rng.integers(15, 75)) if late else 0
        bill.append({
            "invoice_id": f"TC-I-{acct[-5:]}-{inv_month:%Y%m}",
            "account_id": acct,
            "invoice_month": inv_month,
            "amount_billed": float(np.round(mrc_by_acct[acct] * rng.uniform(0.97, 1.06), 2)),
            "amount_paid": float(np.round(0 if dpd > 30 else mrc_by_acct[acct], 2)),
            "days_past_due": dpd,
            "disputed": bool(late and rng.random() < 0.3),
        })
billing = pd.DataFrame(bill)

# ------------------------------------------------------------------ disconnect orders
disc = []
d = 0
cr = circuit.merge(account[["account_id", "latent_risk"]], on="account_id")
for c in cr.itertuples():
    if rng.random() < 0.02 + 0.18 * c.latent_risk ** 2:
        d += 1
        disc.append({
            "order_id": f"TC-DO-{d:05d}",
            "account_id": c.account_id,
            "circuit_id": c.circuit_id,
            "order_status": rng.choice(["Pending", "Pending", "Submitted", "Cancelled"]),
            "created_date": TODAY - timedelta(days=int(rng.integers(1, 60))),
            "reason": rng.choice(["Price", "Moving to competitor", "Site closure", "Consolidation",
                                  "Service quality"]),
        })
disconnect = pd.DataFrame(disc)


# ------------------------------------------------------------------ usage features (Databricks)
def feature_row(account_id, circuit_id, r, fdate, noise=1.0):
    return {
        "account_id": account_id,
        "circuit_id": circuit_id,
        "feature_date": fdate,
        "avg_utilization_pct": float(np.clip(rng.normal(70 - 45 * r, 8 * noise), 2, 99)),
        "utilization_trend_pct": float(np.round(rng.normal(4 - 22 * r, 5 * noise), 2)),
        "trouble_tickets_90d": int(rng.poisson(0.5 + 6 * r)),
        "outage_minutes_90d": float(np.round(rng.gamma(1.5, 20 + 220 * r), 1)),
        "arpu_change_pct": float(np.round(rng.normal(2 - 14 * r, 3 * noise), 2)),
        "competitor_quote_flag": int(rng.random() < 0.05 + 0.6 * r ** 1.5),
        "nps_score": int(np.clip(rng.normal(45 - 70 * r, 12), -100, 100)),
    }


month_ends = [(TODAY.replace(day=1) - timedelta(days=1 + 30 * i)) for i in range(6)]
feat = []
for c in cr.itertuples():
    for i, fd in enumerate(sorted(month_ends)):
        feat.append(feature_row(c.account_id, c.circuit_id, c.latent_risk * (0.7 + 0.06 * i), fd))
usage_features = pd.DataFrame(feat)
latest = usage_features.sort_values("feature_date").groupby(["account_id", "circuit_id"]).tail(1).copy()
latest["snapshot_id"] = f"FS-{TODAY:%Y%m%d}-01"

# Planted ENTERPRISE defects (only in the near-term cohort, so a 90-day review hits them):
ent_near_ids = contract[contract.account_id.isin(ent_ids) & (contract.end_date <= TODAY + timedelta(days=90))].account_id.tolist()
ent_rows = latest[latest.account_id.isin(ent_near_ids)]
dupe = ent_rows.head(1).copy()                                   # duplicate (account, circuit)
dupe["avg_utilization_pct"] = dupe["avg_utilization_pct"] * 0.9
future = ent_rows.iloc[1:4].index                                # dated after the as-of date
latest.loc[future, "feature_date"] = TODAY + timedelta(days=21)
latest = pd.concat([latest, dupe], ignore_index=True)

# ------------------------------------------------------------------ training history (labelled)
train = []
for _ in range(9000):
    r = float(rng.beta(2.0, 4.5))
    row = feature_row("hist", "hist", r, TODAY - timedelta(days=400))
    row["days_to_contract_end"] = int(rng.integers(0, 720))
    row["max_days_past_due"] = int(rng.integers(15, 75)) if rng.random() < (0.05 + 0.5 * r ** 2) else 0
    row["pending_disconnect_flag"] = int(rng.random() < 0.02 + 0.3 * r ** 2)
    logit = (-3.2 + 5.5 * r + 0.9 * row["competitor_quote_flag"] + 1.2 * row["pending_disconnect_flag"]
             + 0.012 * row["max_days_past_due"] - 0.0015 * row["days_to_contract_end"])
    row["churned"] = int(rng.random() < 1 / (1 + np.exp(-logit)))
    train.append(row)
churn_training = pd.DataFrame(train).drop(columns=["account_id", "circuit_id", "feature_date"])

# ------------------------------------------------------------------ MQO prospect candidates
pros = []
for i in range(1, 21):
    pros.append({
        "prospect_id": f"TC-P-{i:04d}",
        "company": (f"Lockwood {SUFFIX[i % len(SUFFIX)]}" if i == 9
                    else f"{PREFIX[(i * 5) % len(PREFIX)]} {SUFFIX[(i * 3) % len(SUFFIX)]}"),
        "segment": rng.choice(["SMB", "MID_MARKET"]),
        "intent_score": float(np.round(rng.uniform(0.62, 0.97), 2)),
        "product_interest": PRODUCTS[i % len(PRODUCTS)][0],
        "source": rng.choice(["Webinar", "Paid search", "Partner referral", "Content download"]),
        "scored_date": TODAY,
        "owner_sf_id": OWNERS[i % len(OWNERS)][0],
    })
prospects = pd.DataFrame(pros)

# ------------------------------------------------------------------ write
spark.sql(f"CREATE SCHEMA IF NOT EXISTS `{CAT}`.`{SF}`")
spark.sql(f"CREATE SCHEMA IF NOT EXISTS `{CAT}`.`{DBX}`")


def write_iceberg(df: pd.DataFrame, name: str, comment: str):
    fq = f"`{CAT}`.`{SF}`.{name}"
    spark.sql(f"DROP TABLE IF EXISTS {fq}")
    spark.createDataFrame(df).writeTo(fq).using("iceberg").create()
    spark.sql(f"COMMENT ON TABLE {fq} IS '{comment}'")


def write_delta(df: pd.DataFrame, name: str, comment: str):
    fq = f"`{CAT}`.`{DBX}`.{name}"
    spark.createDataFrame(df).write.mode("overwrite").option("overwriteSchema", "true").saveAsTable(fq)
    spark.sql(f"COMMENT ON TABLE {fq} IS '{comment}'")


acct_out = account.drop(columns=["latent_risk"])
write_iceberg(acct_out, "account", "MOCK Snowflake TELCO_DB.REVOPS.ACCOUNT. Synthetic.")
write_iceberg(circuit, "circuit", "MOCK Snowflake TELCO_DB.REVOPS.CIRCUIT. Synthetic.")
write_iceberg(contract, "contract", "MOCK Snowflake TELCO_DB.REVOPS.CONTRACT. Synthetic.")
write_iceberg(billing, "billing", "MOCK Snowflake TELCO_DB.REVOPS.BILLING (monthly invoices). Synthetic.")
write_iceberg(disconnect, "disconnect_order", "MOCK Snowflake TELCO_DB.REVOPS.DISCONNECT_ORDER. Synthetic.")
spark.sql(f"""CREATE TABLE IF NOT EXISTS `{CAT}`.`{SF}`.query_history (
  query_id STRING, query_name STRING, query_text STRING, role_name STRING, warehouse_name STRING,
  user_name STRING, query_tag STRING, rows_produced BIGINT, execution_ms BIGINT,
  start_time TIMESTAMP, databricks_statement_id STRING)
  COMMENT 'MOCK Snowflake ACCOUNT_USAGE.QUERY_HISTORY written by the SnowflakeClient adapter.'""")

write_delta(usage_features, "usage_features", "Monthly usage features per account x circuit (Databricks side).")
write_delta(latest, "usage_features_latest",
            "Feature snapshot read by the scoring step. One row per account x circuit is EXPECTED (validated by the gate).")
write_delta(churn_training, "churn_training", "Labelled synthetic history used to train the churn model.")
write_delta(prospects, "mqo_prospect_candidates", "Synthetic marketing-qualified prospects for the scheduled MQO job.")

summary = {
    "accounts": len(account), "circuits": len(circuit), "contracts": len(contract),
    "invoices": len(billing), "disconnect_orders": len(disconnect),
    "usage_features": len(usage_features), "usage_features_latest": len(latest),
    "mid_market_near_term": int(len(mm_near)), "enterprise_near_term": len(ent_near_ids),
    "planted_duplicate": dupe[["account_id", "circuit_id"]].values.tolist(),
    "planted_future_rows": int(len(future)), "prospects": len(prospects),
}
print(summary)
