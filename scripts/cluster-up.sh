#!/usr/bin/env bash
# Create the Kind cluster (idempotent).
source "$(dirname "$0")/lib.sh"

if ! kind get clusters 2>/dev/null | grep -qx "$CLUSTER"; then
  log "creating Kind cluster $CLUSTER"
  kind create cluster --config "$ROOT/kind/cluster.yaml" --wait 120s
else
  # After `make stop` the node container exists but is stopped.
  docker start "$CLUSTER-control-plane" >/dev/null
  wait_for 120 "the Kubernetes API" k get --raw /readyz
fi
k get nodes
