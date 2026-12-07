#!/usr/bin/env bash
set -euo pipefail

CLUSTER_NAME="rag-local"
NETWORK_NAME="${CENTRAL_NETWORK:-centralized-services-net}"

echo ">>> 1. Ensuring k3d cluster '${CLUSTER_NAME}' exists (connected to ${NETWORK_NAME})..."
if ! k3d cluster list | grep -q "${CLUSTER_NAME}"; then
  k3d cluster create "${CLUSTER_NAME}" \
    --network "${NETWORK_NAME}" \
    --port "8000:80@loadbalancer" \
    --port "5173:5173@loadbalancer" \
    --agents 1
fi

echo ">>> 2. Installing KEDA..."
helm repo add kedacore https://kedacore.github.io/charts >/dev/null 2>&1 || true
helm repo update >/dev/null
helm upgrade --install keda kedacore/keda --namespace keda --create-namespace --wait

echo ">>> 3. Initializing LocalStack AWS resources (S3, SQS, DLQ, Secrets Manager)..."
PYTHON_BIN=$( [ -x ".venv/Scripts/python.exe" ] && echo ".venv/Scripts/python.exe" || echo "python" )
PYTHONPATH=. AWS_ENDPOINT_URL="${AWS_ENDPOINT_URL:-http://localhost:4566}" "$PYTHON_BIN" localstack/init_aws.py

echo ">>> 4. Building & importing rag-platform and rag-frontend images into k3d..."
docker build -t rag-platform:local .
docker build -t rag-frontend:local ./frontend
k3d image import rag-platform:local rag-frontend:local -c "${CLUSTER_NAME}"

echo ">>> 5. Deploying rag-platform Helm release (values-local.yaml)..."
helm upgrade --install rag-platform ./charts/rag-platform \
  -f ./charts/rag-platform/values-local.yaml \
  --namespace rag-platform --create-namespace
kubectl rollout status deployment/rag-api -n rag-platform --timeout=120s
kubectl rollout status deployment/rag-frontend -n rag-platform --timeout=120s

echo ">>> Local setup complete! API available at http://localhost:8000"
