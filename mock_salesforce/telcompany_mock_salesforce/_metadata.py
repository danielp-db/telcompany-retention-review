from pathlib import Path

app_name = "telcompany-mock-salesforce"
app_entrypoint = "telcompany_mock_salesforce.backend.app:app"
app_slug = "telcompany_mock_salesforce"
api_prefix = "/api"
dist_dir = Path(__file__).parent / "__dist__"