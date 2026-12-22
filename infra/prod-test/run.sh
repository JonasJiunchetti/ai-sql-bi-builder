#!/usr/bin/env bash
# Tests the production images, compose.prod.yaml and bin/prod together (docs/foundations.md §6.4).
# Works in a throwaway clone, project and registry, on ports 18080, 18443 and 15005 of localhost.
# Needs Docker, git, curl and openssl.
set -euo pipefail

SOURCE="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
PROJECT=ai-sql-bi-builder-prodtest
REGISTRY=127.0.0.1:15005
DOMAIN=app.example.test
WORK="$(mktemp -d)"
SERVER="$WORK/server"

ok() { printf 'ok    %s\n' "$*"; }
fail() {
  printf 'FAIL  %s\n' "$*" >&2
  exit 1
}
# expect <description> <expected> <actual>
expect() {
  [[ "$2" == "$3" ]] || fail "$1: expected '$2', got '$3'"
  ok "$1"
}
# contains <description> <text> <part>
contains() {
  [[ "$2" == *"$3"* ]] || fail "$1: '$3' is not in: $2"
  ok "$1"
}

compose() { IMAGE_TAG=x docker compose -p "$PROJECT" --project-directory "$SERVER" -f "$SERVER/compose.prod.yaml" "$@"; }

cleanup() {
  local rc=$?
  if ((rc != 0)) && [[ -f "$SERVER/compose.prod.yaml" ]]; then
    compose logs --tail 40 proxy api pebble || true
  fi
  [[ ! -f "$SERVER/compose.prod.yaml" ]] || compose down -v --remove-orphans >/dev/null 2>&1 || true
  docker rm -f "$PROJECT-registry" >/dev/null 2>&1 || true
  docker image ls -q "$REGISTRY/*" | sort -u | xargs -r docker rmi -f >/dev/null 2>&1 || true
  rm -rf "$WORK"
  exit "$rc"
}
trap cleanup EXIT

echo "--- Building the images"
(cd "$SOURCE" && docker build -q -f infra/docker/api/Dockerfile.prod -t "$PROJECT-api" .) &
api_build=$!
(cd "$SOURCE" && docker build -q -f infra/docker/proxy/Dockerfile.prod -t "$PROJECT-proxy" .)
wait "$api_build"

inspect="$(docker run --rm "$PROJECT-api" sh -c 'id -u; for t in uv git gcc pytest ruff mypy; do command -v $t; done; find /app -name ".env*" -o -name "*.csv"')" || true
expect "the api image runs as a fixed user, without dev tools or local files" 10001 "$inspect"
expect "the web image has no source, .env or CSV" "" \
  "$(docker run --rm --entrypoint sh "$PROJECT-proxy" -c 'find / -xdev \( -name ".env*" -o -name "*.csv" -o -name "*.tsx" -o -name node_modules \) 2>/dev/null')"

published="$(cd "$SOURCE" && IMAGE_TAG=x APP_DOMAIN=x SAMPLEDB_PASSWORD=x SAMPLEDB_READER_PASSWORD=x \
  docker compose -f compose.prod.yaml config --format json | grep -o '"published": "[0-9]*"' | tr -dc '0-9\n' | xargs)"
expect "only ports 80 and 443 are published" "80 443" "$published"

echo "--- Preparing a throwaway origin, server and registry"
docker run -d --name "$PROJECT-registry" -p "$REGISTRY:5000" \
  registry:3@sha256:5899cc96578f6bebce9d7cf8a910ced5f15b42ca5914544d2552ba8e89cfb92a >/dev/null
export GIT_AUTHOR_NAME=test GIT_AUTHOR_EMAIL=test@example.test GIT_COMMITTER_NAME=test GIT_COMMITTER_EMAIL=test@example.test
ORIGIN="$WORK/origin"
git init -q -b main "$ORIGIN"
(cd "$SOURCE" && git ls-files -z --cached --others --exclude-standard | xargs -0 cp --parents -t "$ORIGIN")
# The same stack, with the test overrides merged in, so bin/prod itself runs unchanged.
(cd "$SOURCE" && docker compose -p "$PROJECT" -f compose.prod.yaml -f compose.prod.test.yaml config \
  --no-interpolate --no-path-resolution --no-env-resolution) |
  sed "s|ghcr.io/jonasjiunchetti/ai-sql-bi-builder|$REGISTRY/app|" >"$ORIGIN/compose.prod.yaml"
pebble="$(docker create "$(sed -n 's/^ *image: \(.*pebble.*\)$/\1/p' "$SOURCE/compose.prod.test.yaml")")"
docker cp -q "$pebble:/test/certs/pebble.minica.pem" "$ORIGIN/pebble-ca.pem"
docker rm "$pebble" >/dev/null

commit() { git -C "$ORIGIN" add -A && git -C "$ORIGIN" commit -q --allow-empty -m "$1" && git -C "$ORIGIN" rev-parse HEAD; }
publish() { # publish <sha> <api image>
  docker tag "$2" "$REGISTRY/app-api:$1"
  docker tag "$PROJECT-proxy" "$REGISTRY/app-proxy:$1"
  docker push -q "$REGISTRY/app-api:$1" >/dev/null
  docker push -q "$REGISTRY/app-proxy:$1" >/dev/null
  docker rmi "$REGISTRY/app-api:$1" "$REGISTRY/app-proxy:$1" >/dev/null
}
FIRST="$(commit first)"
publish "$FIRST" "$PROJECT-api"
git clone -q "$ORIGIN" "$SERVER"
cd "$SERVER"

echo "--- .env checks"
refuses() { # refuses <description> <text>
  local out
  if out="$(bin/prod deploy 2>&1)"; then fail "$1: deploy did not stop"; fi
  contains "$1" "$out" "$2"
}
refuses "a missing .env is refused" "Missing .env"
cp .env.prod.example .env
chmod 644 .env
refuses "a readable .env is refused" "chmod 600"
chmod 600 .env
set_env() { sed -i "s|^$1=.*|$1=$2|" .env; }
set_env APP_DOMAIN "$DOMAIN"
refuses "a placeholder is refused by name" "POSTGRES_PASSWORD still has its placeholder"
set_env POSTGRES_PASSWORD 'bad@secret'
set_env SAMPLEDB_PASSWORD "$(openssl rand -hex 24)"
set_env SAMPLEDB_READER_PASSWORD "$(openssl rand -hex 24)"
set_env ENCRYPTION_KEYS "$(openssl rand -base64 32 | tr '+/' '-_')"
refuses "a password that breaks the URL is refused" "POSTGRES_PASSWORD may only have"
[[ "$(bin/prod deploy 2>&1 || true)" != *bad@secret* ]] || fail "a value was printed"
ok "values are never printed"
set_env POSTGRES_PASSWORD "$(openssl rand -hex 24)"
set_env APP_ENV local
refuses "APP_ENV must be production" "APP_ENV must be production"
set_env APP_ENV production
set_env ACME_DIRECTORY_URL https://pebble:14000/dir

echo "--- First deploy"
bin/prod deploy
expect "the first deploy runs the first commit" "$FIRST" "$(git rev-parse HEAD)"
[[ ! -d backups ]] || fail "a backup was made on the first deploy"
ok "no backup without a database"

web() { curl -sk --max-time 10 --connect-to "$DOMAIN:443:127.0.0.1:18443" --connect-to "$DOMAIN:80:127.0.0.1:18080" "$@"; }
serial() { openssl s_client -connect 127.0.0.1:18443 -servername "$DOMAIN" </dev/null 2>/dev/null | openssl x509 -noout -serial; }
first_serial="$(serial)"

echo "--- HTTPS, routes and headers"
contains "the certificate comes from the test server" \
  "$(openssl s_client -connect 127.0.0.1:18443 -servername "$DOMAIN" </dev/null 2>/dev/null | openssl x509 -noout -issuer)" Pebble
expect "http is redirected to the same path" "301 https://$DOMAIN/dashboards?a=1" \
  "$(web -o /dev/null -w '%{http_code} %{redirect_url}' "http://$DOMAIN/dashboards?a=1")"
expect "an unknown host gets no answer over http" "000" \
  "$(curl -s -o /dev/null -w '%{http_code}' http://127.0.0.1:18080/ || true)"
expect "an unknown host gets no answer over https" "000" \
  "$(curl -sk -o /dev/null -w '%{http_code}' https://127.0.0.1:18443/ || true)"
expect "another Host header on the right TLS name is refused" 421 \
  "$(web -o /dev/null -w '%{http_code}' -H 'Host: other.example' "https://$DOMAIN/")"
page="$(web -D "$WORK/headers" "https://$DOMAIN/dashboards/1")"
contains "a page address returns the app" "$page" '<div id="root"'
headers="$(tr '[:upper:]' '[:lower:]' <"$WORK/headers")"
for h in 'strict-transport-security: max-age=31536000' 'x-content-type-options: nosniff' \
  'referrer-policy: same-origin' 'x-frame-options: deny' "frame-ancestors 'none'" 'cache-control: no-cache'; do
  contains "index.html has $h" "$headers" "$h"
done
asset="$(grep -o '/assets/[^"]*\.js' <<<"$page" | head -n 1)"
contains "hashed files are cached for a long time" "$(web -o /dev/null -D - "https://$DOMAIN$asset")" immutable
expect "a missing asset is a 404" 404 "$(web -o /dev/null -w '%{http_code}' "https://$DOMAIN/assets/none.js")"
health="$(web -D - "https://$DOMAIN/api/health")"
contains "the api answers through the proxy" "$health" "200"
contains "api answers have the security headers" "$(tr '[:upper:]' '[:lower:]' <<<"$health")" "strict-transport-security"

echo "--- Sign-in"
printf 'a-long-test-password\n' | bin/prod create-admin --email admin@example.test --name Admin --password-stdin
login() { web -H 'Content-Type: application/json' -H "Origin: https://$DOMAIN" "$@" "https://$DOMAIN/api/auth/login"; }
cookie="$(login -c "$WORK/jar" -o /dev/null -D - -d '{"email":"admin@example.test","password":"a-long-test-password"}' | tr '[:upper:]' '[:lower:]' | grep '^set-cookie')" ||
  fail "sign-in did not set a cookie"
contains "the session cookie is Secure" "$cookie" "secure"
contains "the session cookie is HttpOnly" "$cookie" "httponly"
new_user() { # new_user <origin> <email>
  web -b "$WORK/jar" -o /dev/null -w '%{http_code}' -H "Origin: $1" -H 'Content-Type: application/json' \
    -H 'X-Forwarded-Proto: http' -H 'X-Forwarded-Host: evil.example' \
    -d "{\"email\":\"$2\",\"name\":\"T\",\"role\":\"viewer\",\"temporary_password\":\"another-long-password\"}" "https://$DOMAIN/api/users"
}
expect "a change from the app is saved, whatever X-Forwarded-* the client sends" 201 "$(new_user "https://$DOMAIN" a@example.test)"
expect "a change from another site is refused" 403 "$(new_user https://evil.example b@example.test)"

codes=""
for _ in $(seq 25); do
  codes+="$(login -o "$WORK/last" -w '%{http_code} ' -H "X-Forwarded-For: 10.9.9.$_" -d '{"email":"nobody@example.test","password":"wrong"}')"
done
contains "many sign-in attempts are limited" "$codes" "429 429"
contains "the limit answers in the api's error format" "$(cat "$WORK/last")" '{"detail":{"code":"too_many_attempts"'
other="$(compose exec -T api python - <<PY
import ssl, urllib.request, json
ctx = ssl._create_unverified_context()
body = json.dumps({"email": "admin@example.test", "password": "a-long-test-password"}).encode()
req = urllib.request.Request("https://$DOMAIN/api/auth/login", body, {"Content-Type": "application/json"})
print(urllib.request.urlopen(req, context=ctx).status)
PY
)"
expect "another address can still sign in" 200 "$other"

echo "--- Restart"
compose restart proxy >/dev/null 2>&1
for _ in $(seq 20); do [[ -z "$(serial 2>/dev/null || true)" ]] || break; sleep 1; done
expect "a restart keeps the certificate" "$first_serial" "$(serial)"

echo "--- Backups"
bin/prod backup
dump="$(ls backups)"
expect "the backup is private" "600 700" "$(stat -c %a "backups/$dump" backups | xargs)"
compose exec -T -u root db sh -c 'printf "#!/bin/sh\necho partial\nexit 1\n" >/usr/local/bin/pg_dump && chmod +x /usr/local/bin/pg_dump'
if bin/prod backup >/dev/null 2>&1; then fail "a broken backup was reported as good"; fi
expect "a backup that fails midway leaves no file" "$dump" "$(ls -A backups)"
running_image() { compose ps --format '{{.Image}}' api; }

echo "--- Second deploy, failures and rollback"
SECOND="$(commit second)"
if out="$(bin/prod deploy 2>&1)"; then fail "a version without images was deployed"; fi
contains "a version without images is refused" "$out" "could not be downloaded"
expect "the running version is untouched" "$REGISTRY/app-api:$FIRST $FIRST" "$(running_image) $(git rev-parse HEAD)"

publish_with_migration() { # publish_with_migration <sha> <upgrade statement>
  mkdir -p "$WORK/image"
  printf 'revision = "9999"\ndown_revision = "0007"\nfrom alembic import op\n\ndef upgrade() -> None:\n    %s\n' "$2" >"$WORK/image/9999_test.py"
  printf 'FROM %s\nCOPY 9999_test.py /app/migrations/versions/\n' "$PROJECT-api" >"$WORK/image/Dockerfile"
  docker build -q -t "$PROJECT-api-next" "$WORK/image" >/dev/null
  publish "$1" "$PROJECT-api-next"
}
publish_with_migration "$SECOND" 'op.execute("SELECT broken")'
if out="$(bin/prod deploy 2>&1)"; then fail "deploy went on without a backup"; fi
contains "a failed backup stops the deploy" "$out" "The backup failed"
compose exec -T -u root db rm /usr/local/bin/pg_dump
if out="$(bin/prod deploy 2>&1)"; then fail "a broken migration was deployed"; fi
contains "a failed migration stops the deploy" "$out" "The migration failed"
expect "the old version still runs" "$REGISTRY/app-api:$FIRST $FIRST" "$(running_image) $(git rev-parse HEAD)"

THIRD="$(commit third)"
publish_with_migration "$THIRD" 'op.execute("CREATE TABLE test_only (id int)")'
bin/prod deploy
expect "the new version runs" "$REGISTRY/app-api:$THIRD $THIRD" "$(running_image) $(git rev-parse HEAD)"
expect "a new deploy keeps the certificate" "$first_serial" "$(serial)"
out="$(bin/prod deploy "$FIRST" 2>&1)" || fail "the rollback failed: $out"
contains "a rollback past a migration warns" "$out" "Migrations were skipped"
expect "the older version runs again" "$REGISTRY/app-api:$FIRST $FIRST" "$(running_image) $(git rev-parse HEAD)"
expect "the api still works" 200 "$(web -o /dev/null -w '%{http_code}' "https://$DOMAIN/api/health")"
out="$(bin/prod status 2>&1)"
contains "status shows the version" "$out" "Version: $FIRST"
contains "status shows the certificate's end date" "$out" "valid until"

echo "--- Another certificate server"
set_env ACME_DIRECTORY_URL https://pebble:14000/dir?second
bin/prod deploy "$FIRST" >/dev/null 2>&1
[[ "$(serial)" != "$first_serial" ]] || fail "the old certificate was reused"
ok "switching the server gets a new certificate"

echo "All production checks passed."
