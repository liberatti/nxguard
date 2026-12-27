#!/usr/bin/env bash
set -euo pipefail

# Ensure storage and runtime directories have least-privilege ownership without sudo.
mkdir -p /data /opt/nxguard/data /opt/nxguard/static /opt/nxguard/keystore \
    /opt/nxguard/logs /opt/nxguard/logs/access /opt/nxguard/logs/audit \
    /opt/nxguard/run /opt/nxguard/cache /opt/nxguard/temp

chown -R nxguard-admin:nxguard-admin /data /opt/nxguard/data
chmod 0750 /data /opt/nxguard/data

chown -R nxguard-admin:nxguard-proxy /opt/nxguard/static /opt/nxguard/keystore \
    /opt/nxguard/nginx /opt/nxguard/modsec /opt/nxguard/luajit /opt/nxguard/lualib /opt/nxguard/html
chmod 0750 /opt/nxguard/keystore

chown -R nxguard-proxy:nxguard-admin /opt/nxguard/logs /opt/nxguard/run /opt/nxguard/cache /opt/nxguard/temp
find /opt/nxguard/logs -type d -exec chmod 2775 {} +
find /opt/nxguard/run /opt/nxguard/cache /opt/nxguard/temp -type d -exec chmod 0775 {} +

# Start the root-owned NGINX control socket daemon so nxguard-admin never needs sudo.
PYTHONPATH=/opt/nxguard/admin python3 /opt/nxguard/admin/api/gunicorn_controller.py &
CTL_PID=$!
trap 'kill -TERM "$CTL_PID" 2>/dev/null || true' EXIT

for _ in $(seq 1 50); do
    if [ -S /opt/nxguard/run/engine-ctl.sock ]; then
        break
    fi
    sleep 0.1
done

exec runuser -u nxguard-admin -- "$@"
