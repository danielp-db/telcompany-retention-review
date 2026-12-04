# Databricks job task: offer-policy document -> volume -> chunks (Delta, CDF) -> Vector Search index.
from __future__ import annotations

import io
import re
import time
from datetime import date

from databricks.sdk import WorkspaceClient
from databricks.sdk.service.vectorsearch import (
    DeltaSyncVectorIndexSpecRequest,
    EmbeddingSourceColumn,
    PipelineType,
    VectorIndexType,
)
from pyspark.sql import SparkSession

import os, sys  # noqa: E401
sys.path.insert(0, os.path.dirname(os.getcwd()))  # make src/ importable (job tasks run with cwd = this script's folder)

from telcompany_core.jobparams import params

p = params("catalog", "schema", "vs_endpoint")
CAT, DBX, VS_EP = p["catalog"], p["schema"], p["vs_endpoint"]
TABLE = f"{CAT}.{DBX}.offer_policy_chunks"
INDEX = f"{CAT}.{DBX}.offer_policy_index"
DOC = "Telcompany_Retention_Offer_Policy_RET-POL-7_v3.2.md"

POLICY = f"""# Telcompany Retention Offer Policy (RET-POL-7, v3.2)
Owner: Revenue Operations. Effective {date.today():%Y-%m-01}. Applies to Business accounts (SMB, Mid-Market, Enterprise).

## 1. Scope and eligibility
This policy governs retention offers for accounts whose contract ends within 120 days or who show
disconnect risk. A retention offer requires a current churn score from the registered Telcompany churn
model (@champion) and the contract terms of record. Offers are made per account; circuit-level
remediation may be listed inside an account offer.

## 2. Discount authority tiers
Discount percentages are incremental to the account's current contract discount.
- Tier A, 0% to 10%: account owner discretion. No approval needed.
- Tier B, above 10% up to 15%: auto-approved when the offer matches an RO code in Section 3.
- Tier C, above 15% up to 25%: requires Revenue Operations manager approval before any customer contact
  or CRM follow-up task is created.
- Above 25% total effective discount (current + incremental): prohibited. Escalate to Deal Desk.

## 3. Offer catalog
- RO-1 Service health remediation. For accounts with 4+ trouble tickets or 240+ outage minutes in 90 days.
  Engineering review plus a one-time service credit up to 5% of annual MRC. Discount equivalent: 5%.
- RO-2 Term extension. 8% for a 24-month renewal, 12% for a 36-month renewal. Best for healthy usage
  with contract end inside 90 days.
- RO-3 Bandwidth upgrade at the same MRC. For utilization above 75% or rising trend. Discount
  equivalent: 10%.
- RO-4 Competitive match. Up to 20% when a competitor quote is documented (competitor_quote_flag = 1).
  Offers above 15% fall in Tier C and need manager approval.
- RO-5 Executive retention package. 18% to 22% plus a named executive sponsor, for churn score 0.80
  or higher AND total MRC of $5,000 or more. Always Tier C.
- RO-6 Payment plan. For accounts more than 30 days past due. No discount; route to collections review
  first and pair with another RO code only after the plan is agreed.

## 4. Disqualifiers and routing
- A disconnect order already Submitted routes to the Save Desk, not a retention offer.
- Disputed invoices must be resolved before any discount above Tier A.
- Accounts with auto-renew on and churn score below 0.40 need no offer; monitor only.

## 5. Stacking rules
Only one discounted RO code per account per renewal cycle. RO-1 credits may stack with RO-2 or RO-3
but not with RO-4 or RO-5. The total effective discount may never exceed 25%.

## 6. Documentation standard
Every recommendation must cite: the churn score and its as-of date, the contract end date and term,
the current discount, and the RO code with this policy's section number. Recommendations without
citations are rejected by the workflow.

## 7. Follow-up and SLAs
Create a CRM follow-up task for the account owner within 1 business day of approval, due within
5 business days. Tier C approvals must be decided within 2 business days. Re-running a review in the
same renewal cycle must not create duplicate tasks.
"""

spark = SparkSession.builder.getOrCreate()
w = WorkspaceClient()

# 1) document in the volume
vol_path = f"/Volumes/{CAT}/{DBX}/docs/{DOC}"
w.files.upload(vol_path, io.BytesIO(POLICY.encode()), overwrite=True)

# 2) chunk by section
chunks = []
for i, part in enumerate(re.split(r"\n(?=## )", POLICY)):
    title = part.strip().splitlines()[0].lstrip("# ").strip()
    m = re.match(r"(\d+)\.", title)
    chunks.append({
        "chunk_id": f"RET-POL-7-{i:02d}",
        "section": f"Section {m.group(1)}" if m else "Header",
        "title": title,
        "content": part.strip(),
        "doc_name": DOC,
        "doc_version": "3.2",
        "source_path": vol_path,
    })
spark.createDataFrame(chunks).write.mode("overwrite").option("overwriteSchema", "true").saveAsTable(TABLE)
spark.sql(f"ALTER TABLE {TABLE} SET TBLPROPERTIES (delta.enableChangeDataFeed = true)")
spark.sql(f"COMMENT ON TABLE {TABLE} IS 'Chunks of the Telcompany retention offer policy (RET-POL-7) for retrieval.'")

# 3) delta-sync index with managed embeddings
existing = None
try:
    existing = w.vector_search_indexes.get_index(INDEX)
except Exception:
    pass
if existing is None:
    w.vector_search_indexes.create_index(
        name=INDEX,
        endpoint_name=VS_EP,
        primary_key="chunk_id",
        index_type=VectorIndexType.DELTA_SYNC,
        delta_sync_index_spec=DeltaSyncVectorIndexSpecRequest(
            source_table=TABLE,
            pipeline_type=PipelineType.TRIGGERED,
            embedding_source_columns=[EmbeddingSourceColumn(
                name="content", embedding_model_endpoint_name="databricks-gte-large-en")],
            columns_to_sync=["chunk_id", "section", "title", "content", "doc_name", "doc_version"],
        ),
    )
for _ in range(90):
    idx = w.vector_search_indexes.get_index(INDEX)
    if idx.status and idx.status.ready:
        break
    time.sleep(20)
else:
    raise RuntimeError("index not ready")
if existing is not None:
    w.vector_search_indexes.sync_index(INDEX)
    time.sleep(30)

res = w.vector_search_indexes.query_index(
    index_name=INDEX, columns=["chunk_id", "section", "title"],
    query_text="competitive match above 15 percent approval", num_results=2)
print("index ready; probe:", res.result.data_array)
