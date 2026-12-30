#!/bin/bash
# Gives the forecaster on this Mac fresh AWS keys. They can only read the clean table, and stop working by themselves.
# Run:  bash scripts/new_keys.sh
# They work for 1 hour: AWS allows no more when you borrow a role with keys that are themselves temporary (aws login).
set -euo pipefail
cd "$(dirname "$0")/.."
export AWS_PROFILE=greenwindow
KUBECTL="kubectl --context kind-greenwindow --namespace greenwindow"

# 1. Ask AWS to lend us the reader role for a while.
ROLE=$(terraform -chdir=infra/collector output -raw reader_role)
KEYS=$(aws sts assume-role --role-arn "$ROLE" --role-session-name forecaster-on-mac \
  --duration-seconds 3600 --output text \
  --query 'Credentials.[AccessKeyId,SecretAccessKey,SessionToken,Expiration]')
read -r ID SECRET TOKEN UNTIL <<< "$KEYS"

# 2. Save the keys in a Secret. The first command only writes the YAML, the second creates or updates it.
$KUBECTL create secret generic aws-keys \
  --from-literal=AWS_ACCESS_KEY_ID="$ID" \
  --from-literal=AWS_SECRET_ACCESS_KEY="$SECRET" \
  --from-literal=AWS_SESSION_TOKEN="$TOKEN" \
  --dry-run=client --output yaml | $KUBECTL apply -f -

# 3. Settings are read only when a container starts, so start a new one.
$KUBECTL rollout restart deployment/forecaster-v1

echo "Done. The keys work until $UNTIL (UTC)."
