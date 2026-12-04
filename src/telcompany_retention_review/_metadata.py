from pathlib import Path

app_name = "telcompany-retention-review"
app_entrypoint = "telcompany_retention_review.backend.app:app"
app_slug = "telcompany_retention_review"
api_prefix = "/api"
dist_dir = Path(__file__).parent / "__dist__"