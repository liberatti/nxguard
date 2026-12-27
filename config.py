"""Global configuration variables and environment settings for NXGuard."""

import json
import os
import re
import secrets
import socket

import pytz

APP_BASE = os.environ.get("APP_BASE", ".")
APP_CONTEXT = os.getenv("APP_CONTEXT", "/nxg")
try:
    APP_VERSION = json.load(open(os.path.join(APP_BASE, "package.json")))["version"]
except Exception:
    APP_VERSION = "develop"

SERVER_ID = (os.getenv("SERVERID") or "").strip() or socket.gethostname()

BASE_PATH = "/opt/nxguard"
LUA_LIBS_PATH = f"{BASE_PATH}/luajit/share/lua/5.1"
DB_PATH = "/data"
LOGS_PATH = f"{BASE_PATH}/logs"
INDEX_TEMPLATE_NAME = "nxguard_trn_template"
ELASTICSEARCH_SEED_DIR = f"{BASE_PATH}/admin/engine/elasticsearch"
ELASTICSEARCH_SSL_VERIFY = bool(os.environ.get("ELASTICSEARCH_SSL_VERIFY", "false"))

ENGINE_BASE = f"{BASE_PATH}/nginx"
ENGINE_VERSION = "1.27.1"
_raw_worker_processes = (os.environ.get("NGINX_WORKER_PROCESSES") or "").strip().lower()
NGINX_WORKER_PROCESSES = (
    str(int(_raw_worker_processes))
    if (_raw_worker_processes.isdigit() and int(_raw_worker_processes) > 0)
    else "auto"
)

REPLICATE_MAX_RETRIES = 3
DATETIME_FMT = "%Y-%m-%dT%H:%M:%S.%fZ"
TZ = pytz.timezone("UTC")

MAINTENANCE_WINDOW = "01:00"
CERTIFICATE_RENEW = int(os.environ.get("CERTIFICATE_RENEW", "7"))

LOGLEVEL = os.environ.get("LOGLEVEL", "INFO").upper()

# Security config
KEY_SIZE = 2048
JWT_SECRET_KEY = os.environ.get("JWT_SECRET_KEY") or secrets.token_urlsafe(32)
JWT_EXPIRE = 3600
JWT_AUD = "nxg"

# Cluster config
NXGUARD_ROLE = (os.environ.get("NXGUARD_ROLE") or "main").strip().lower()
NXGUARD_ENDPOINT = os.environ.get("NXGUARD_ENDPOINT", "http://localhost:5000/nxg")
NXGUARD_API_KEY = os.environ.get("NXGUARD_API_KEY", secrets.token_urlsafe(32))
API_KEY = NXGUARD_API_KEY
API_HEADERS = {"User-Agent": f"NXGuard/{APP_VERSION}", "x-api-key": NXGUARD_API_KEY}
CORS = {
    r"/*": {
        "origins": re.compile(r"^https?://.*"),
        "methods": ["GET", "POST", "PUT", "DELETE", "PATCH", "OPTIONS"],
        "allow_headers": [
            "Content-Type",
            "Authorization",
            "X-Requested-With",
            "Account-ID",
            "Refresh-Token",
            "pragma",
        ],
        "expose_headers": [
            "Content-Type",
            "Authorization",
            "X-Total-Count",
            "X-Page",
            "X-Size",
        ],
        "supports_credentials": True,
        "max_age": 3600,
    }
}

MASKED_HEADERS = [
    "Authorization",
    "X-Requested-With",
    "Account-ID",
    "Refresh-Token",
    "Cookie",
]
MASKED_HEADERS_SET = frozenset(h.lower() for h in MASKED_HEADERS)

COMMON_LOG_FORMATS = (
    "%d/%b/%Y:%H:%M:%S %z",
    "%Y-%m-%d %H:%M:%S",
    "%Y-%m-%dT%H:%M:%S%z",
    "%Y-%m-%dT%H:%M:%S.%fZ",
    "%Y-%m-%dT%H:%M:%S",
    "%a %b %d %H:%M:%S %Y",
)

SEVERITY_WEIGHTS = {
    "2": 5,
    "3": 4,
    "4": 3,
    "5": 2,
    "1": 2,
}

UA_REGEX = re.compile(
    r"(Firefox|Chrome|Safari|Edg(?:e)?|OPR|Opera|PostmanRuntime|curl|Python-requests|Wget)/(\d+)(?:\.(\d+))?",
    re.IGNORECASE,
)

SCORE_REGEX = re.compile(
    r"(?:Total\s*(?:Anomaly\s*)?Score|Score|Matched Data):\s*(\d+)",
    re.IGNORECASE,
)


def get(key: str, default=None):
    """Retrieve configuration variable by name, falling back to default."""
    return globals().get(key, default)
