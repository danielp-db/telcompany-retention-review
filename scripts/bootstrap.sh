#!/usr/bin/env bash
# One-time bootstrap (idempotent) for things that must exist before `bundle deploy`:
#   - secret scope telcompany_sf with:
#       writer_client_id / writer_client_secret  -> M2M OAuth creds of SP telcompany-sf-writer
#       sf_client_id / sf_client_secret          -> mock Salesforce "integration user" connected-app creds
#   - READ on the scope for the writer SP (scheduled job runs as it)
# Secrets are generated and written directly; nothing is printed.
set -euo pipefail
PROFILE="${PROFILE:?set PROFILE to your Databricks CLI profile}"
SCOPE="${SCOPE:-telcompany_sf}"
SP_ID="${SP_ID:?set SP_ID to the workspace SCIM id of SP telcompany-sf-writer}"
SP_APP_ID="${SP_APP_ID:?set SP_APP_ID to the application id of SP telcompany-sf-writer}"

db() { databricks --profile "$PROFILE" "$@"; }

if ! db secrets list-scopes -o json | grep -q "\"$SCOPE\""; then
  db secrets create-scope "$SCOPE"
fi

have() { db secrets list-secrets "$SCOPE" -o json | grep -q "\"$1\""; }

if ! have writer_client_secret; then
  db service-principal-secrets-proxy create "$SP_ID" -o json \
    | python3 -c "import json,sys; print(json.load(sys.stdin)['secret'], end='')" \
    | db secrets put-secret "$SCOPE" writer_client_secret
fi
have writer_client_id || db secrets put-secret "$SCOPE" writer_client_id --string-value "$SP_APP_ID"
have sf_client_id || db secrets put-secret "$SCOPE" sf_client_id --string-value "3MVG9TelcompanySandboxIntegration"
if ! have sf_client_secret; then
  python3 -c "import secrets; print(secrets.token_urlsafe(32), end='')" | db secrets put-secret "$SCOPE" sf_client_secret
fi

db secrets put-acl "$SCOPE" "$SP_APP_ID" READ

# The scheduled job runs as the writer SP and installs the telcompany_core wheel from the bundle
# folder in the deployer's home: give the SP read access (run again after the first deploy).
BUNDLE_DIR="/Workspace/Users/$(db current-user me -o json | python3 -c "import json,sys;print(json.load(sys.stdin)['userName'])")/.bundle/telcompany-service-team"
if OID=$(db workspace get-status "$BUNDLE_DIR" -o json 2>/dev/null | python3 -c "import json,sys;print(json.load(sys.stdin)['object_id'])"); then
  db workspace update-permissions directories "$OID" --json "{\"access_control_list\":[{\"service_principal_name\":\"$SP_APP_ID\",\"permission_level\":\"CAN_READ\"}]}" >/dev/null
fi
echo "bootstrap complete: scope=$SCOPE keys=$(db secrets list-secrets "$SCOPE" -o json | python3 -c "import json,sys;print(','.join(s['key'] for s in json.load(sys.stdin)))")"
