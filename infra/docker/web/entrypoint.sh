#!/bin/sh
# Install node_modules into the named volume when it is empty or the lockfile changed.
set -eu
stamp=node_modules/.lock-hash
if [ -f package-lock.json ]; then
  want=$(sha256sum package-lock.json | cut -d' ' -f1)
  have=$(cat "$stamp" 2>/dev/null || true)
  if [ "$want" != "$have" ]; then
    echo "web: installing dependencies (npm ci)"
    npm ci
    echo "$want" > "$stamp"
  fi
fi
exec "$@"
