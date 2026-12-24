#!/usr/bin/env bash
# After the cluster and Gitea exist: load images, create secrets, seed Gitea,
# install Argo CD and hand the rest to GitOps (the root Application).
source "$(dirname "$0")/lib.sh"

log "loading local images into Kind"
for img in "$BACKSTAGE_IMAGE" "$TOOLS_IMAGE"; do
  kind load docker-image "$img" --name "$CLUSTER" >/dev/null
done

log "creating secrets (values stay in .wayfinder/, never in git)"
k create namespace wayfinder --dry-run=client -o yaml | k apply -f - >/dev/null
MINIO_USER=wayfinder
k -n wayfinder create secret generic wayfinder-minio \
  --from-literal=MINIO_ROOT_USER="$MINIO_USER" \
  --from-literal=MINIO_ROOT_PASSWORD="$(secret minio-password)" \
  --dry-run=client -o yaml | k apply -f - >/dev/null
k -n wayfinder create secret generic wayfinder-portal-secrets \
  --from-literal=POSTGRES_PASSWORD="$(secret postgres-password)" \
  --from-literal=GITEA_USERNAME="$GITEA_ADMIN" \
  --from-literal=GITEA_TOKEN="$(cat "$STATE/gitea-token")" \
  --from-literal=WAYFINDER_METRICS_TOKEN="$(secret metrics-token)" \
  --from-literal=TECHDOCS_S3_ACCESS_KEY="$MINIO_USER" \
  --from-literal=TECHDOCS_S3_SECRET_KEY="$(secret minio-password)" \
  --dry-run=client -o yaml | k apply -f - >/dev/null

seed() {
  ( cd "$ROOT/tools"
    GITEA_URL="$GITEA_URL" GITEA_USERNAME="$GITEA_ADMIN" GITEA_TOKEN="$(cat "$STATE/gitea-token")" \
    TECHDOCS_S3_ENDPOINT="http://$CLUSTER-control-plane:30900" \
    TECHDOCS_S3_ACCESS_KEY="$MINIO_USER" TECHDOCS_S3_SECRET_KEY="$(secret minio-password)" \
      uv run --quiet wayfinder "$@" )
}

log "seeding Gitea: groups, platform/gitops, platform/templates"
seed seed --root "$ROOT" --phase platform

log "installing Argo CD $ARGOCD_VERSION"
k create namespace argocd --dry-run=client -o yaml | k apply -f - >/dev/null
k apply -k "$ROOT/argocd" --server-side --force-conflicts >/dev/null
k -n argocd rollout status deployment argocd-repo-server --timeout=300s >/dev/null
k -n argocd rollout status deployment argocd-server --timeout=300s >/dev/null
k -n argocd rollout status deployment argocd-applicationset-controller --timeout=300s >/dev/null
k -n argocd rollout status statefulset argocd-application-controller --timeout=300s >/dev/null

log "applying the root Application (app of apps)"
k apply -f "$ROOT/gitops/bootstrap/root.yaml" >/dev/null

log "waiting for Argo CD to sync the platform"
for app in minio wayfinder-portal metrics env-cleanup; do
  wait_for 600 "Application $app" sh -c \
    "kubectl --context $KCTX -n argocd get application $app -o jsonpath='{.status.sync.status}/{.status.health.status}' | grep -qx 'Synced/Healthy'"
  log "  $app: Synced/Healthy"
done

log "seeding the repos with docs; each push runs its TechDocs pipeline"
seed seed --root "$ROOT" --phase docs
seed wait-pipelines --workflow techdocs --timeout 900
