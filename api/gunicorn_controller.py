"""Privileged Unix-socket control daemon for NGINX lifecycle operations.

Allows the unprivileged nxguard-admin process to validate, start, reload, and
terminate NGINX without sudo or setuid binaries (compatible with no-new-privileges).
"""

import grp
import json
import os
import shutil
import signal
import socket
import subprocess
import sys

_ADMIN_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if _ADMIN_DIR not in sys.path:
    sys.path.insert(0, _ADMIN_DIR)

import config as _config

BASE_PATH = _config.BASE_PATH
SOCK_PATH = os.path.join(BASE_PATH, "run", "engine-ctl.sock")
NGINX_BIN = os.path.join(BASE_PATH, "nginx", "sbin", "nginx")
TEST_CONF = os.path.join(BASE_PATH, "nginx", "conf", "tests", "nginx.conf")
ACTIVE_CONF = os.path.join(BASE_PATH, "nginx", "conf", "enabled", "nginx.conf")

_ACTIONS = {
    "test": [NGINX_BIN, "-c", TEST_CONF, "-t"],
    "reload": [NGINX_BIN, "-c", ACTIVE_CONF, "-s", "reload"],
    "start": [NGINX_BIN, "-c", ACTIVE_CONF],
    "kill": ["pkill", "-9", "nginx"],
}


def _handle_request(raw: bytes) -> dict:
    try:
        payload = json.loads(raw.decode("utf-8", errors="replace"))
    except Exception:
        return {"returncode": 1, "stderr": "Invalid JSON control payload"}

    action = (payload.get("action") or "").strip().lower()
    cmd = _ACTIONS.get(action)
    if not cmd:
        return {"returncode": 1, "stderr": f"Unsupported action: {action}"}

    try:
        proc = subprocess.run(cmd, capture_output=True, text=True, timeout=30)
        return {
            "returncode": proc.returncode,
            "stdout": proc.stdout,
            "stderr": proc.stderr,
        }
    except Exception as exc:
        return {"returncode": 1, "stderr": str(exc)}


def _cleanup(signum=None, frame=None):
    try:
        if os.path.exists(SOCK_PATH):
            os.remove(SOCK_PATH)
    except OSError:
        pass
    if signum is not None:
        sys.exit(0)


def main():
    os.makedirs(os.path.dirname(SOCK_PATH), exist_ok=True)
    _cleanup()

    signal.signal(signal.SIGTERM, _cleanup)
    signal.signal(signal.SIGINT, _cleanup)

    srv = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
    srv.bind(SOCK_PATH)

    try:
        grp.getgrnam("nxguard-admin")
        shutil.chown(SOCK_PATH, user="root", group="nxguard-admin")
    except KeyError:
        pass
    os.chmod(SOCK_PATH, 0o660)
    srv.listen(16)

    while True:
        conn, _ = srv.accept()
        with conn:
            data = conn.recv(4096)
            if not data:
                continue
            resp = _handle_request(data)
            conn.sendall(json.dumps(resp).encode("utf-8"))


if __name__ == "__main__":
    main()
