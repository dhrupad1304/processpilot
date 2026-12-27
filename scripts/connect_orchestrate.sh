#!/bin/bash
# Import ProcessPilot into the active watsonx Orchestrate environment (draft).
# Usage: bash scripts/connect_orchestrate.sh https://your-public-url
set -euo pipefail
cd "$(dirname "$0")/.."
URL="${1:?Give the public https URL of the ProcessPilot API}"; URL="${URL%/}"
O=.venv/bin/orchestrate
key() { grep "^$1=" .env | cut -d= -f2-; }

curl -fsS "$URL/health" >/dev/null || { echo "Cannot reach $URL/health. Is the app running?"; exit 1; }
.venv/bin/python -m scripts.export_openapi "$URL"

connect() { # app id, key
  [ -n "$2" ] || { echo "The key for $1 is empty in .env"; exit 1; }
  "$O" connections add -a "$1" || echo "Continuing: $1 may already exist"
  "$O" connections configure -a "$1" --env draft -t team -k api_key -u "$URL"
  "$O" connections set-credentials -a "$1" --env draft --api-key "$2"
}
connect processpilot_user "$(key CUSTOMER_API_KEY)"
connect processpilot_agent "$(key AGENT_API_KEY)"

"$O" tools import -k openapi -f orchestrate/user_assist_openapi.json -a processpilot_user
"$O" tools import -k openapi -f orchestrate/agent_assist_openapi.json -a processpilot_agent
"$O" knowledge-bases import -f orchestrate/refund_policy_kb.yaml
"$O" agents import -f orchestrate/agents/user_assist.yaml
"$O" agents import -f orchestrate/agents/agent_assist.yaml
echo "Finished. Open Orchestrate and test both agents in the preview chat."
