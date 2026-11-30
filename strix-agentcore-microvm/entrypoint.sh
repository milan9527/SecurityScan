#!/bin/bash
set -euo pipefail
unset HTTP_PROXY HTTPS_PROXY ALL_PROXY http_proxy https_proxy all_proxy
mkdir -p /workspace/screenshots /workspace/.agent-browser-screenshots "$HOME/.pki/nssdb"
if [ ! -f "$HOME/.pki/nssdb/cert9.db" ]; then
  certutil -N -d "sql:$HOME/.pki/nssdb" --empty-password
fi
certutil -A -n "Testing Root CA" -t "C,," -i /app/certs/ca.crt -d "sql:$HOME/.pki/nssdb"
caido-cli --listen 127.0.0.1:48080 --allow-guests --no-logging --no-open \
  --import-ca-cert /app/certs/ca.p12 --import-ca-cert-pass '' > /tmp/caido_startup.log 2>&1 &
for attempt in $(seq 1 60); do
  if curl -sf -H 'Content-Type: application/json' -d '{"query":"{ __typename }"}' http://127.0.0.1:48080/graphql >/dev/null; then
    exec /opt/strix/.venv/bin/python /opt/adapter/server.py
  fi
  sleep 1
done
cat /tmp/caido_startup.log >&2
exit 1
