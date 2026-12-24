#!/usr/bin/env bash
# Disk used by the Wayfinder demo, measured, not estimated.
source "$(dirname "$0")/lib.sh"
bytes() { numfmt --to=iec --suffix=B "$1"; }
total=0
row() { printf '  %-44s %10s\n' "$1" "$(bytes "$2")"; total=$((total + $2)); }

echo "Wayfinder disk use"
# Volume sizes as Docker reports them (docker system df -v), in bytes.
vol_bytes() {
  docker system df -v --format '{{json .}}' | python3 -c '
import json, sys
for v in json.load(sys.stdin)["Volumes"]:
    if v["Name"] == sys.argv[1]:
        print(v["Size"].removesuffix("B"))' "$1" | numfmt --from=iec
}
# Kind node: containerd's images and every volume of the cluster live in its /var volume.
nodevol=$(docker inspect -f '{{range .Mounts}}{{if eq .Destination "/var"}}{{.Name}}{{end}}{{end}}' \
  "$CLUSTER-control-plane" 2>/dev/null) && [ -n "$nodevol" ] \
  && row "Kind node /var (cluster images, PVs)" "$(vol_bytes "$nodevol")"
[ -n "$(docker volume ls -q -f name='^wayfinder-gitea$')" ] \
  && row "volume wayfinder-gitea (repos, registry)" "$(vol_bytes wayfinder-gitea)"
[ -n "$(docker volume ls -q -f name='^wayfinder-runner$')" ] \
  && row "volume wayfinder-runner (runner state)" "$(vol_bytes wayfinder-runner)"
# Host images: the ones built here, plus Gitea, the runner and the Kind node image.
node_image=$(docker inspect -f "{{.Config.Image}}" "$CLUSTER-control-plane" 2>/dev/null)
for img in wayfinder-backstage:local wayfinder-tools:local wayfinder-ci:local \
  "$GITEA_IMAGE" "$RUNNER_IMAGE" ${node_image:+"$node_image"}; do
  s=$(docker image inspect -f '{{.Size}}' "$img" 2>/dev/null) || continue
  row "image ${img%%@*}" "$s"
done
for d in backstage/node_modules backstage/packages/backend/dist tools/.venv; do
  [ -d "$ROOT/$d" ] && row "$d (build only)" "$(du -sb "$ROOT/$d" | cut -f1)"
done
printf '  %-44s %10s\n' "total" "$(bytes $total)"
