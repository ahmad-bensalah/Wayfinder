# Shared settings and helpers for the Wayfinder scripts. Sourced, not run.
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
STATE="$ROOT/.wayfinder"            # local secrets and ids, gitignored
mkdir -p "$STATE"

CLUSTER=wayfinder
KCTX="kind-$CLUSTER"
NET=kind                            # docker network Kind creates

GITEA_IMAGE=gitea/gitea:1.22.6-rootless
RUNNER_IMAGE=gitea/act_runner:0.2.11
GITEA_NAME=wayfinder-gitea
RUNNER_NAME=wayfinder-runner
# Public wildcard DNS: resolves to 127.0.0.1 on the host; inside the cluster
# CoreDNS and /etc/hosts entries point the same name at the Gitea container.
# (Not *.localhost: curl and git resolve those to loopback without DNS.)
GITEA_HOST=gitea.127.0.0.1.nip.io
GITEA_PORT=3001                     # same port inside and outside the container
GITEA_URL="http://$GITEA_HOST:$GITEA_PORT"
GITEA_ADMIN=wayfinder-admin         # local demo admin, password generated per install

CI_IMAGE=wayfinder-ci:local
TOOLS_IMAGE=wayfinder-tools:local
BACKSTAGE_IMAGE=wayfinder-backstage:local

ARGOCD_VERSION=v2.13.2

k() { kubectl --context "$KCTX" "$@"; }
log() { printf '\033[1;35m==>\033[0m %s\n' "$*"; }

# Generate a random secret once and keep it in .wayfinder/<name>.
secret() {
  local f="$STATE/$1"
  [ -s "$f" ] || (umask 077; head -c 32 /dev/urandom | base64 | tr -dc 'A-Za-z0-9' | head -c 32 > "$f")
  cat "$f"
}

gitea_ip() {
  docker inspect -f "{{(index .NetworkSettings.Networks \"$NET\").IPAddress}}" "$GITEA_NAME"
}

wait_for() { # wait_for <seconds> <description> <command...>
  local t=$1 d=$2; shift 2
  for _ in $(seq "$t"); do "$@" >/dev/null 2>&1 && return 0; sleep 1; done
  echo "timed out waiting for $d" >&2; return 1
}
