#!/usr/bin/env bash
# Writes a short-lived, read-only kubeconfig for AI SRE tools (no Secrets, no exec, no changes).
# Usage: ./scripts/ai-kubeconfig.sh [output-file] [hours]
set -euo pipefail
OUT="${1:-$HOME/.kube/ai-reader.config}"
HOURS="${2:-12}"
SERVER=$(kubectl config view --raw --minify -o jsonpath='{.clusters[0].cluster.server}')
CA=$(kubectl config view --raw --minify -o jsonpath='{.clusters[0].cluster.certificate-authority-data}')
TOKEN=$(kubectl create token ai-sre-reader -n ai-tools --duration="${HOURS}h")
rm -f "$OUT"
kubectl config --kubeconfig="$OUT" set-cluster aks --server="$SERVER" > /dev/null
kubectl config --kubeconfig="$OUT" set clusters.aks.certificate-authority-data "$CA" > /dev/null
kubectl config --kubeconfig="$OUT" set-credentials ai-sre-reader --token="$TOKEN" > /dev/null
kubectl config --kubeconfig="$OUT" set-context ai --cluster=aks --user=ai-sre-reader --namespace=staging > /dev/null
kubectl config --kubeconfig="$OUT" use-context ai > /dev/null
chmod 600 "$OUT"
echo "Read-only kubeconfig written to $OUT (valid ${HOURS}h)"
