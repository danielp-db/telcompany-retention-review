# Telcompany Retention Review: a governed agentic workflow on Databricks

A small team takes one agentic workflow, an **at-risk account retention review**, from build to a governed service for business users who never open a Databricks workspace. Everything ships as one Declarative Automation Bundle (DAB).

A Revenue Ops manager asks a question in plain language. The workflow:

1. clarifies the request into a structured spec (segment, renewal window, as-of date)
2. reads contract, billing and disconnect data from Snowflake (mocked) under a service role
3. scores churn risk with a registered model on Model Serving
4. runs a validation gate (row counts reconcile, no duplicate keys, no future-dated features)
5. drafts retention offers, each citing its score, contract terms and offer-policy section (Vector Search)
6. pauses for human approval, with the state checkpointed in Lakebase so it survives a closed browser or a redeploy
7. writes approved Tasks to Salesforce (mocked) through **one governed writer identity**, idempotent by external ID

A scheduled job reuses the same writer, identity and audit trail with no human in the loop. An operator view shows every run, its queries, records, timings, tokens and cost, plus MLflow traces.

> **All data is synthetic. Snowflake and Salesforce are mocks.** Snowflake is a set of managed Iceberg tables behind a `SnowflakeClient` adapter. Salesforce is a Databricks App exposing a Salesforce-shaped REST API on Lakebase.

## Architecture

| Layer | Component |
|---|---|
| UI | `telcompany-retention-review` Databricks App (React + FastAPI, built with [apx](https://github.com/databricks-solutions/apx)), group-gated: `service_team_manager` requests and approves, `service_team_operator` sees the operator view only |
| Orchestration and state | LangGraph in the app backend, Lakebase (Postgres) checkpointer and run registry |
| Models | Foundation Model API (intake + drafting agents), churn model on Model Serving, offer-policy Vector Search index |
| Data | Mock Snowflake schema (managed Iceberg), Databricks usage features in Unity Catalog |
| Write-back | `telcompany_core.sf_writer`: one service principal, retries, read-back confirmation, audit table |
| Batch | `[Telcompany] MQO Batch` job, run as the same writer service principal (schedule ships paused) |
| Ops | Operator tab, audit tables, MLflow experiment `/Shared/telcompany-service-team` |

The architecture decks are in [`docs/`](docs/): `architecture-deck.html` (6 slides), `architecture-2-slides.html` and `demo-cases-3-slides.html`. They are self-contained HTML; `docs/_build_decks.py` regenerates them.

## Repository layout

> **This is the `demo` branch: no build step.** The bundle points straight at files. Both apps deploy from plain Python folders, with their React UI already built (`__dist__/`), and the jobs run plain Python scripts. The full development setup lives on `main`: apx projects, UI source, lockfiles and the build scripts.

```
databricks.yml                 bundle, variables, dev target
resources/                     apps.yml · foundation.yml (schemas, volume, experiment, Lakebase) · jobs.yml
src/                           retention-review app source + shared library + job scripts
  requirements.txt               app dependencies (installed by Databricks Apps)
  telcompany_retention_review/   FastAPI + LangGraph backend, prebuilt UI in __dist__/
  telcompany_core/               shared library: SnowflakeClient, sf_writer, audit, tracing, Lakebase
  setup/                         setup + reset job tasks (synthetic data, model, index, Lakebase DDL, grants)
  jobs/mqo_batch.py              scheduled MQO batch
mock_salesforce/               mock Salesforce app source (self-contained)
  requirements.txt
  telcompany_mock_salesforce/    FastAPI backend, prebuilt UI in __dist__/
scripts/bootstrap.sh           one-time secret scope setup
docs/                          architecture decks (not deployed)
local/                         your per-workspace overrides (gitignored, see local/README.md)
```

## Prerequisites

**Tools:** the Databricks CLI (tested with v1.18). Nothing else: no Python, Node or build tools needed locally.

**Workspace:**
- Unity Catalog with a catalog you can create schemas in
- a serverless SQL warehouse
- Databricks Apps, Lakebase (autoscaling projects) and serverless jobs enabled
- an existing Vector Search endpoint
- a Foundation Model API chat endpoint (default `databricks-claude-sonnet-5-5`; change `llm_endpoint` if needed)
- account groups `service_team_manager` and `service_team_operator`
- a service principal named `telcompany-sf-writer` (the governed writer identity)

## Configure

Set the required variables in a gitignored override file, `local/<name>.yml`. You can also pass them as `--var name=value` on each command.

```yaml
targets:
  dev:
    workspace:
      host: https://<your-workspace>.cloud.databricks.com
      profile: <your-profile>
    variables:
      catalog: <your_catalog>                # default: telcompany
      warehouse_id: <sql-warehouse-id>
      writer_sp_app_id: <telcompany-sf-writer application id>
      vs_endpoint: <existing-vector-search-endpoint>
      owner_role_id: <your Lakebase role id, e.g. jane-doe>
```

Optional variables, with defaults in `databricks.yml`: `schema`, `sf_schema`, `llm_endpoint`, `churn_endpoint`, `manager_group`, `operator_group`, `secret_scope`, `lakebase_project`, `experiment_path`, `workspace_user` (defaults to the deploying user).

## Deploy

```bash
# 1. One-time: secret scope with the writer SP's OAuth secret + mock Salesforce client creds (idempotent)
PROFILE=<your-profile> SP_ID=<writer SP SCIM id> SP_APP_ID=<writer SP application id> ./scripts/bootstrap.sh

# 2. Upload the files and create/update every resource (no build step)
databricks bundle deploy

# 3. Create data, churn model + endpoint, offer-policy index, Lakebase DDL and grants
databricks bundle run setup

# 4. Start the apps
databricks bundle run retention_review
databricks bundle run mock_salesforce

# 5. Re-run bootstrap once so the writer SP can read the deployed bundle folder (used by the MQO job)
PROFILE=<your-profile> SP_ID=... SP_APP_ID=... ./scripts/bootstrap.sh
```

Add yourself to `service_team_manager`, open the `telcompany-retention-review` app (Compute → Apps) and pick an example question.

## Run the demo

| Step | Action |
|---|---|
| Reset | `databricks bundle run reset`: regenerates synthetic data relative to today, clears runs, audit, Tasks and MQOs, and re-seeds open MQOs |
| Happy path | *"Which of our mid-size customers renewing soon are at risk?"* → answer the clarifying question → review recommendations → approve → Tasks appear in the mock Salesforce app |
| Durable approval | While a run awaits approval, close the tab and redeploy. The run is still waiting when you come back |
| Idempotency | **Re-run Salesforce step** → `0 created, N already existed` |
| Validation gate | *"Retention review for enterprise accounts with contracts ending in the next 90 days."* → blocked: duplicate keys and future-dated features |
| Access control | Move yourself to `service_team_operator` → requests are denied and logged, the Operator tab opens |
| Scheduled writer | Run `[Telcompany] MQO Batch`: same writer SP, skips prospects with an open MQO, retries a simulated lock error |

The churn endpoint scales to zero, so the first request after idle can take a few minutes.

## Notes

- **Shared code.** The jobs import `telcompany_core` from `src/`. Each job script adds `src/` to `sys.path` because serverless tasks run with the working directory set to the script's folder. The mock Salesforce app keeps its own copy of the small Lakebase helper (`backend/lakebase.py`) so its folder is self-contained.
- **Changing the UI.** Edit and rebuild on `main` (`apx build`), then copy the new `__dist__/` here.
- **One app worker** (`--workers 1`) is deliberate. The LangGraph runner resumes pending runs on startup and must not double-execute them.
- **Approver check.** `TC_REQUIRE_DIFFERENT_APPROVER` is `false` so one presenter can request and approve. Set it to `true` to enforce separation of duties.

## License

Released under the [DB license](LICENSE.md). See [NOTICE.md](NOTICE.md) and [DEPENDENCIES.md](DEPENDENCIES.md). Report security issues per [SECURITY.md](SECURITY.md).
