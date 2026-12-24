#!/usr/bin/env bash
# Let the cluster reach Gitea by the same name the browser uses (gitea.127.0.0.1.nip.io:3001):
#   - the node's containerd pulls images from Gitea's registry over plain HTTP;
#   - CoreDNS answers gitea.127.0.0.1.nip.io for pods (Argo CD, Backstage, jobs).
source "$(dirname "$0")/lib.sh"

ip=$(gitea_ip)
node="$CLUSTER-control-plane"
log "wiring $node to Gitea at $ip"

docker exec "$node" sh -c "
  grep -q ' $GITEA_HOST\$' /etc/hosts || echo '$ip $GITEA_HOST' >> /etc/hosts
  mkdir -p /etc/containerd/certs.d/$GITEA_HOST:$GITEA_PORT
  cat > /etc/containerd/certs.d/$GITEA_HOST:$GITEA_PORT/hosts.toml <<EOF
server = \"$GITEA_URL\"
[host.\"$GITEA_URL\"]
  capabilities = [\"pull\", \"resolve\"]
  skip_verify = true
EOF"

corefile=$(k -n kube-system get configmap coredns -o jsonpath='{.data.Corefile}')
# Drop any hosts block a previous run added, then add the current one after `ready`.
new=$(python3 -c '
import re, sys
ip, host = sys.argv[1], sys.argv[2]
core = re.sub(r"\n\s*hosts \{[^}]*\}", "", sys.stdin.read())
core = re.sub(r"(\n(\s*)ready\n)",
              lambda m: f"{m.group(1)}{m.group(2)}hosts {{\n{m.group(2)}   {ip} {host}\n"
                        f"{m.group(2)}   fallthrough\n{m.group(2)}}}\n", core, count=1)
print(core, end="")
' "$ip" "$GITEA_HOST" <<<"$corefile")
if [ "$new" != "$corefile" ]; then
  k -n kube-system create configmap coredns --from-literal=Corefile="$new" --dry-run=client -o yaml \
    | k apply -f - >/dev/null 2>&1
  k -n kube-system rollout restart deployment coredns >/dev/null
  k -n kube-system rollout status deployment coredns --timeout=90s >/dev/null
fi
log "cluster can reach $GITEA_URL"
