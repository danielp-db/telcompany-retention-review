# Local overrides

`databricks.yml` includes every `local/*.yml`, and git ignores them. Use one to pin your workspace and environment-specific IDs without committing them. See the **Configure** section of the top-level README for the full list of variables.

```yaml
targets:
  dev:
    workspace:
      host: https://<your-workspace>.cloud.databricks.com
      profile: <your-profile>
    variables:
      catalog: <your_catalog>
      warehouse_id: <sql-warehouse-id>
      writer_sp_app_id: <telcompany-sf-writer application id>
      vs_endpoint: <existing-vector-search-endpoint>
      owner_role_id: <your Lakebase role id>
```

`local/*.env` is ignored too. It's a handy place for the `bootstrap.sh` variables (`PROFILE`, `SP_ID`, `SP_APP_ID`).
