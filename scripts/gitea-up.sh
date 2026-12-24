#!/usr/bin/env bash
# Start Gitea (GitLab-style theme) and its Actions runner on the Kind docker network.
source "$(dirname "$0")/lib.sh"

theme() {
  # GitLab-style vocabulary: derive the locale from Gitea's own English file,
  # so only the words change and every other string stays Gitea's.
  local out="$ROOT/gitea/custom/options/locale/locale_en-US.ini"
  docker run --rm --entrypoint gitea "$GITEA_IMAGE" embedded view options/locale/locale_en-US.ini \
    | sed -E -e 's/Pull Requests/Merge Requests/g; s/Pull Request/Merge Request/g' \
             -e 's/pull requests/merge requests/g; s/pull request/merge request/g' \
             -e 's/(^|[^_.a-z])Organizations/\1Groups/g; s/(^|[^_.a-z])Organization/\1Group/g' \
             -e 's/(^|[^_.a-z])organizations/\1groups/g; s/(^|[^_.a-z])organization/\1group/g' \
    > "$out"
}

start_gitea() {
  if docker inspect "$GITEA_NAME" >/dev/null 2>&1; then
    docker start "$GITEA_NAME" >/dev/null
  else
    docker volume create wayfinder-gitea >/dev/null
    docker run -d --name "$GITEA_NAME" --network "$NET" --restart unless-stopped \
      -p 127.0.0.1:$GITEA_PORT:$GITEA_PORT \
      -v wayfinder-gitea:/var/lib/gitea \
      -v "$ROOT/gitea/custom:/var/lib/gitea/custom:ro" \
      -e GITEA__server__ROOT_URL="$GITEA_URL/" \
      -e GITEA__server__HTTP_PORT=$GITEA_PORT \
      -e GITEA__server__DOMAIN=$GITEA_HOST \
      -e GITEA__database__DB_TYPE=sqlite3 \
      -e GITEA__security__INSTALL_LOCK=true \
      -e GITEA__service__DISABLE_REGISTRATION=true \
      -e GITEA__service__REQUIRE_SIGNIN_VIEW=false \
      -e GITEA__repository__DEFAULT_BRANCH=main \
      -e GITEA__actions__ENABLED=true \
      -e GITEA__actions__DEFAULT_ACTIONS_URL=github \
      -e GITEA__packages__ENABLED=true \
      -e GITEA__webhook__ALLOWED_HOST_LIST='*' \
      -e GITEA__ui__THEMES=wayfinder-lab,gitea-light,gitea-dark \
      -e GITEA__ui__DEFAULT_THEME=wayfinder-lab \
      -e GITEA__ui__SHOW_USER_EMAIL=false \
      -e GITEA__DEFAULT__APP_NAME="Wayfinder Code" \
      "$GITEA_IMAGE" >/dev/null
  fi
  log "waiting for Gitea"
  wait_for 120 "Gitea" curl -fsS "$GITEA_URL/api/healthz"
}

admin_token() {
  local pw tok
  pw=$(secret gitea-admin-password)
  if ! docker exec "$GITEA_NAME" gitea admin user list --admin | grep -q "$GITEA_ADMIN"; then
    docker exec "$GITEA_NAME" gitea admin user create --admin --username "$GITEA_ADMIN" \
      --password "$pw" --email "$GITEA_ADMIN@wayfinder.test" --must-change-password=false >/dev/null
  fi
  if [ ! -s "$STATE/gitea-token" ]; then
    tok=$(curl -fsS -u "$GITEA_ADMIN:$pw" -H 'Content-Type: application/json' \
      -d "{\"name\":\"wayfinder-$(date +%s)\",\"scopes\":[\"all\"]}" \
      "$GITEA_URL/api/v1/users/$GITEA_ADMIN/tokens" | python3 -c 'import sys,json;print(json.load(sys.stdin)["sha1"])')
    (umask 077; printf %s "$tok" > "$STATE/gitea-token")
  fi
}

start_runner() {
  docker inspect "$RUNNER_NAME" >/dev/null 2>&1 && { docker start "$RUNNER_NAME" >/dev/null; return; }
  local reg ip
  reg=$(docker exec "$GITEA_NAME" gitea actions generate-runner-token)
  ip=$(gitea_ip)
  sed -e "s/@GITEA_IP@/$ip/g" "$ROOT/gitea/runner.yaml" > "$STATE/runner.yaml"
  docker volume create wayfinder-runner >/dev/null
  docker run -d --name "$RUNNER_NAME" --network "$NET" --restart unless-stopped \
    --add-host "$GITEA_HOST:$ip" \
    -v /var/run/docker.sock:/var/run/docker.sock \
    -v wayfinder-runner:/data \
    -v "$STATE/runner.yaml:/config.yaml:ro" \
    -e CONFIG_FILE=/config.yaml \
    -e GITEA_INSTANCE_URL="$GITEA_URL" \
    -e GITEA_RUNNER_REGISTRATION_TOKEN="$reg" \
    -e GITEA_RUNNER_NAME=wayfinder-runner \
    "$RUNNER_IMAGE" >/dev/null
}

theme
start_gitea
admin_token
start_runner
log "Gitea is up at $GITEA_URL (admin: $GITEA_ADMIN, password in .wayfinder/gitea-admin-password)"
