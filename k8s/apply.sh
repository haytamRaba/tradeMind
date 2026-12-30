#!/usr/bin/env bash
# Apply TradeMind to a Kubernetes cluster in the correct order.
#
# Usage: ./k8s/apply.sh
#
# Step 0 is manual: create the secret from k8s/secret.yaml.example and replace
# the two CHANGE_ME values. Run it once before the first deploy.
set -euo pipefail

cd "$(dirname "$0")"

echo "==> 1. Namespace"
kubectl apply -f namespace.yaml

echo "==> 2. Secret"
echo "    Fill in k8s/secret.yaml.example, save it as k8s/secret.yaml, then run:"
echo "      kubectl apply -f k8s/secret.yaml"
echo "    Not applying it automatically so a real password stays out of git."
read -r -p "    Did you create and apply k8s/secret.yaml? [y/N] " answer
if [[ "$answer" != "y" && "$answer" != "Y" ]]; then
  echo "Aborting. Create the secret, then run this script again."
  exit 1
fi

echo "==> 3. Database"
kubectl apply -f postgres.yaml
echo "    Waiting for PostgreSQL to accept connections..."
kubectl -n trademind rollout status statefulset/postgres --timeout=180s

echo "==> 4. Database migrations (one-shot job)"
# A Job cannot be re-created under the same name while the old one exists.
# Delete it first so the script can be re-run safely.
kubectl -n trademind delete job migrate --ignore-not-found
kubectl apply -f migrate-job.yaml
kubectl -n trademind wait --for=condition=complete job/migrate --timeout=180s

echo "==> 5. API"
kubectl apply -f api.yaml
kubectl -n trademind rollout status deployment/api --timeout=180s

echo "==> 6. Streamlit"
kubectl apply -f streamlit.yaml
kubectl -n trademind rollout status deployment/streamlit --timeout=180s

echo "==> Done."
echo "    Port-forward the API:   kubectl -n trademind port-forward svc/api 8000:8000"
echo "    Port-forward Streamlit: kubectl -n trademind port-forward svc/streamlit 8501:8501"