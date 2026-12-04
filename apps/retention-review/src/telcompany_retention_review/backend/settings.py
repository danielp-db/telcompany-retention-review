"""Runtime settings (env vars set by the DAB app config)."""
from __future__ import annotations

import os
from dataclasses import dataclass, field


def _env(k: str, d: str = "") -> str:
    return os.environ.get(k, d)


@dataclass(frozen=True)
class Settings:
    catalog: str = field(default_factory=lambda: _env("TC_CATALOG", "telcompany"))
    schema: str = field(default_factory=lambda: _env("TC_SCHEMA", "service_team"))
    sf_schema: str = field(default_factory=lambda: _env("TC_SF_SCHEMA", "sf_service_team"))
    warehouse_id: str = field(default_factory=lambda: _env("TC_WAREHOUSE_ID", ""))
    llm_endpoint: str = field(default_factory=lambda: _env("TC_LLM_ENDPOINT", "databricks-claude-sonnet-5-5"))
    churn_endpoint: str = field(default_factory=lambda: _env("TC_CHURN_ENDPOINT", "telcompany-churn"))
    vs_index: str = field(default_factory=lambda: _env(
        "TC_VS_INDEX", "telcompany.service_team.offer_policy_index"))
    manager_group: str = field(default_factory=lambda: _env("TC_MANAGER_GROUP", "service_team_manager"))
    operator_group: str = field(default_factory=lambda: _env("TC_OPERATOR_GROUP", "service_team_operator"))
    mock_sf_app: str = field(default_factory=lambda: _env("TC_MOCK_SF_APP", "telcompany-mock-salesforce"))
    experiment_path: str = field(default_factory=lambda: _env("TC_EXPERIMENT_PATH", "/Shared/telcompany-service-team"))
    lakebase_endpoint: str = field(default_factory=lambda: _env(
        "TC_LAKEBASE_ENDPOINT", "projects/telcompany-service-team/branches/production/endpoints/primary"))
    pg_database: str = field(default_factory=lambda: _env("TC_PG_DATABASE", "workflow_state"))
    writer_client_id: str = field(default_factory=lambda: _env("TC_WRITER_CLIENT_ID"))
    writer_client_secret: str = field(default_factory=lambda: _env("TC_WRITER_CLIENT_SECRET"))
    sf_client_id: str = field(default_factory=lambda: _env("TC_SF_CLIENT_ID"))
    sf_client_secret: str = field(default_factory=lambda: _env("TC_SF_CLIENT_SECRET"))
    require_different_approver: bool = field(
        default_factory=lambda: _env("TC_REQUIRE_DIFFERENT_APPROVER", "false").lower() == "true")
    dashboard_id: str = field(default_factory=lambda: _env("TC_DASHBOARD_ID"))
    approval_threshold_pct: float = 15.0
    max_total_discount_pct: float = 25.0
    # Estimated list prices for the cost column (labelled "est." in the UI).
    llm_usd_per_m_in: float = 3.0
    llm_usd_per_m_out: float = 15.0
    warehouse_usd_per_hour: float = 8.4      # serverless SQL, Small (est.)
    serving_usd_per_call: float = 0.0004     # CPU Small, scale-to-zero (est.)


SETTINGS = Settings()
