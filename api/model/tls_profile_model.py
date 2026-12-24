import re
from typing import Any, Dict, List

from marshmallow import EXCLUDE, Schema, ValidationError, fields, post_load, validates_schema

PROTOCOL_CATALOG: List[Dict[str, Any]] = [
    {
        "name": "TLSv1.3",
        "label": "TLS 1.3",
        "strength": "strong",
        "deprecated": False,
    },
    {
        "name": "TLSv1.2",
        "label": "TLS 1.2",
        "strength": "strong",
        "deprecated": False,
    },
    {
        "name": "TLSv1.1",
        "label": "TLS 1.1",
        "strength": "weak",
        "deprecated": True,
    },
    {
        "name": "TLSv1",
        "label": "TLS 1.0",
        "strength": "weak",
        "deprecated": True,
    },
]

CIPHER_CATALOG: List[Dict[str, Any]] = [
    # Strong (AEAD + ECDHE)
    {
        "openssl_name": "ECDHE-ECDSA-AES256-GCM-SHA384",
        "iana_name": "TLS_ECDHE_ECDSA_WITH_AES_256_GCM_SHA384",
        "kex": "ECDHE",
        "auth": "ECDSA",
        "encryption": "AES-256-GCM",
        "mac": "AEAD",
        "min_tls": "TLSv1.2",
        "strength": "strong",
    },
    {
        "openssl_name": "ECDHE-RSA-AES256-GCM-SHA384",
        "iana_name": "TLS_ECDHE_RSA_WITH_AES_256_GCM_SHA384",
        "kex": "ECDHE",
        "auth": "RSA",
        "encryption": "AES-256-GCM",
        "mac": "AEAD",
        "min_tls": "TLSv1.2",
        "strength": "strong",
    },
    {
        "openssl_name": "ECDHE-ECDSA-CHACHA20-POLY1305",
        "iana_name": "TLS_ECDHE_ECDSA_WITH_CHACHA20_POLY1305_SHA256",
        "kex": "ECDHE",
        "auth": "ECDSA",
        "encryption": "CHACHA20-POLY1305",
        "mac": "AEAD",
        "min_tls": "TLSv1.2",
        "strength": "strong",
    },
    {
        "openssl_name": "ECDHE-RSA-CHACHA20-POLY1305",
        "iana_name": "TLS_ECDHE_RSA_WITH_CHACHA20_POLY1305_SHA256",
        "kex": "ECDHE",
        "auth": "RSA",
        "encryption": "CHACHA20-POLY1305",
        "mac": "AEAD",
        "min_tls": "TLSv1.2",
        "strength": "strong",
    },
    {
        "openssl_name": "ECDHE-ECDSA-AES128-GCM-SHA256",
        "iana_name": "TLS_ECDHE_ECDSA_WITH_AES_128_GCM_SHA256",
        "kex": "ECDHE",
        "auth": "ECDSA",
        "encryption": "AES-128-GCM",
        "mac": "AEAD",
        "min_tls": "TLSv1.2",
        "strength": "strong",
    },
    {
        "openssl_name": "ECDHE-RSA-AES128-GCM-SHA256",
        "iana_name": "TLS_ECDHE_RSA_WITH_AES_128_GCM_SHA256",
        "kex": "ECDHE",
        "auth": "RSA",
        "encryption": "AES-128-GCM",
        "mac": "AEAD",
        "min_tls": "TLSv1.2",
        "strength": "strong",
    },
    # Compatible (AEAD + DHE)
    {
        "openssl_name": "DHE-RSA-AES256-GCM-SHA384",
        "iana_name": "TLS_DHE_RSA_WITH_AES_256_GCM_SHA384",
        "kex": "DHE",
        "auth": "RSA",
        "encryption": "AES-256-GCM",
        "mac": "AEAD",
        "min_tls": "TLSv1.2",
        "strength": "compatible",
    },
    {
        "openssl_name": "DHE-RSA-CHACHA20-POLY1305",
        "iana_name": "TLS_DHE_RSA_WITH_CHACHA20_POLY1305_SHA256",
        "kex": "DHE",
        "auth": "RSA",
        "encryption": "CHACHA20-POLY1305",
        "mac": "AEAD",
        "min_tls": "TLSv1.2",
        "strength": "compatible",
    },
    {
        "openssl_name": "DHE-RSA-AES128-GCM-SHA256",
        "iana_name": "TLS_DHE_RSA_WITH_AES_128_GCM_SHA256",
        "kex": "DHE",
        "auth": "RSA",
        "encryption": "AES-128-GCM",
        "mac": "AEAD",
        "min_tls": "TLSv1.2",
        "strength": "compatible",
    },
    # Weak / Legacy (CBC / SHA-1 / non-PFS RSA)
    {
        "openssl_name": "ECDHE-ECDSA-AES256-SHA384",
        "iana_name": "TLS_ECDHE_ECDSA_WITH_AES_256_CBC_SHA384",
        "kex": "ECDHE",
        "auth": "ECDSA",
        "encryption": "AES-256-CBC",
        "mac": "SHA384",
        "min_tls": "TLSv1.2",
        "strength": "weak",
    },
    {
        "openssl_name": "ECDHE-RSA-AES256-SHA384",
        "iana_name": "TLS_ECDHE_RSA_WITH_AES_256_CBC_SHA384",
        "kex": "ECDHE",
        "auth": "RSA",
        "encryption": "AES-256-CBC",
        "mac": "SHA384",
        "min_tls": "TLSv1.2",
        "strength": "weak",
    },
    {
        "openssl_name": "ECDHE-ECDSA-AES128-SHA256",
        "iana_name": "TLS_ECDHE_ECDSA_WITH_AES_128_CBC_SHA256",
        "kex": "ECDHE",
        "auth": "ECDSA",
        "encryption": "AES-128-CBC",
        "mac": "SHA256",
        "min_tls": "TLSv1.2",
        "strength": "weak",
    },
    {
        "openssl_name": "ECDHE-RSA-AES128-SHA256",
        "iana_name": "TLS_ECDHE_RSA_WITH_AES_128_CBC_SHA256",
        "kex": "ECDHE",
        "auth": "RSA",
        "encryption": "AES-128-CBC",
        "mac": "SHA256",
        "min_tls": "TLSv1.2",
        "strength": "weak",
    },
    {
        "openssl_name": "DHE-RSA-AES256-SHA256",
        "iana_name": "TLS_DHE_RSA_WITH_AES_256_CBC_SHA256",
        "kex": "DHE",
        "auth": "RSA",
        "encryption": "AES-256-CBC",
        "mac": "SHA256",
        "min_tls": "TLSv1.2",
        "strength": "weak",
    },
    {
        "openssl_name": "DHE-RSA-AES128-SHA256",
        "iana_name": "TLS_DHE_RSA_WITH_AES_128_CBC_SHA256",
        "kex": "DHE",
        "auth": "RSA",
        "encryption": "AES-128-CBC",
        "mac": "SHA256",
        "min_tls": "TLSv1.2",
        "strength": "weak",
    },
    {
        "openssl_name": "ECDHE-ECDSA-AES256-SHA",
        "iana_name": "TLS_ECDHE_ECDSA_WITH_AES_256_CBC_SHA",
        "kex": "ECDHE",
        "auth": "ECDSA",
        "encryption": "AES-256-CBC",
        "mac": "SHA1",
        "min_tls": "TLSv1",
        "strength": "weak",
    },
    {
        "openssl_name": "ECDHE-RSA-AES256-SHA",
        "iana_name": "TLS_ECDHE_RSA_WITH_AES_256_CBC_SHA",
        "kex": "ECDHE",
        "auth": "RSA",
        "encryption": "AES-256-CBC",
        "mac": "SHA1",
        "min_tls": "TLSv1",
        "strength": "weak",
    },
    {
        "openssl_name": "ECDHE-ECDSA-AES128-SHA",
        "iana_name": "TLS_ECDHE_ECDSA_WITH_AES_128_CBC_SHA",
        "kex": "ECDHE",
        "auth": "ECDSA",
        "encryption": "AES-128-CBC",
        "mac": "SHA1",
        "min_tls": "TLSv1",
        "strength": "weak",
    },
    {
        "openssl_name": "ECDHE-RSA-AES128-SHA",
        "iana_name": "TLS_ECDHE_RSA_WITH_AES_128_CBC_SHA",
        "kex": "ECDHE",
        "auth": "RSA",
        "encryption": "AES-128-CBC",
        "mac": "SHA1",
        "min_tls": "TLSv1",
        "strength": "weak",
    },
    {
        "openssl_name": "DHE-RSA-AES256-SHA",
        "iana_name": "TLS_DHE_RSA_WITH_AES_256_CBC_SHA",
        "kex": "DHE",
        "auth": "RSA",
        "encryption": "AES-256-CBC",
        "mac": "SHA1",
        "min_tls": "TLSv1",
        "strength": "weak",
    },
    {
        "openssl_name": "DHE-RSA-AES128-SHA",
        "iana_name": "TLS_DHE_RSA_WITH_AES_128_CBC_SHA",
        "kex": "DHE",
        "auth": "RSA",
        "encryption": "AES-128-CBC",
        "mac": "SHA1",
        "min_tls": "TLSv1",
        "strength": "weak",
    },
    {
        "openssl_name": "AES256-GCM-SHA384",
        "iana_name": "TLS_RSA_WITH_AES_256_GCM_SHA384",
        "kex": "RSA",
        "auth": "RSA",
        "encryption": "AES-256-GCM",
        "mac": "AEAD",
        "min_tls": "TLSv1.2",
        "strength": "weak",
    },
    {
        "openssl_name": "AES128-GCM-SHA256",
        "iana_name": "TLS_RSA_WITH_AES_128_GCM_SHA256",
        "kex": "RSA",
        "auth": "RSA",
        "encryption": "AES-128-GCM",
        "mac": "AEAD",
        "min_tls": "TLSv1.2",
        "strength": "weak",
    },
    {
        "openssl_name": "AES256-SHA256",
        "iana_name": "TLS_RSA_WITH_AES_256_CBC_SHA256",
        "kex": "RSA",
        "auth": "RSA",
        "encryption": "AES-256-CBC",
        "mac": "SHA256",
        "min_tls": "TLSv1.2",
        "strength": "weak",
    },
    {
        "openssl_name": "AES128-SHA256",
        "iana_name": "TLS_RSA_WITH_AES_128_CBC_SHA256",
        "kex": "RSA",
        "auth": "RSA",
        "encryption": "AES-128-CBC",
        "mac": "SHA256",
        "min_tls": "TLSv1.2",
        "strength": "weak",
    },
    {
        "openssl_name": "AES256-SHA",
        "iana_name": "TLS_RSA_WITH_AES_256_CBC_SHA",
        "kex": "RSA",
        "auth": "RSA",
        "encryption": "AES-256-CBC",
        "mac": "SHA1",
        "min_tls": "TLSv1",
        "strength": "weak",
    },
    {
        "openssl_name": "AES128-SHA",
        "iana_name": "TLS_RSA_WITH_AES_128_CBC_SHA",
        "kex": "RSA",
        "auth": "RSA",
        "encryption": "AES-128-CBC",
        "mac": "SHA1",
        "min_tls": "TLSv1",
        "strength": "weak",
    },
]

TLS13_CIPHERSUITE_CATALOG: List[Dict[str, Any]] = [
    {
        "name": "TLS_AES_256_GCM_SHA384",
        "encryption": "AES-256-GCM",
        "mac": "AEAD",
        "strength": "strong",
    },
    {
        "name": "TLS_CHACHA20_POLY1305_SHA256",
        "encryption": "CHACHA20-POLY1305",
        "mac": "AEAD",
        "strength": "strong",
    },
    {
        "name": "TLS_AES_128_GCM_SHA256",
        "encryption": "AES-128-GCM",
        "mac": "AEAD",
        "strength": "strong",
    },
]

ECDH_CURVE_CATALOG: List[Dict[str, Any]] = [
    {"name": "X25519", "bits": 253, "strength": "strong"},
    {"name": "prime256v1", "bits": 256, "strength": "strong"},
    {"name": "secp384r1", "bits": 384, "strength": "strong"},
    {"name": "secp521r1", "bits": 521, "strength": "strong"},
]

SESSION_TIMEOUT_OPTIONS: List[str] = ["5m", "10m", "30m", "1h", "4h"]

PROTOCOL_NAMES = {item["name"] for item in PROTOCOL_CATALOG}
CIPHER_MAP = {item["openssl_name"]: item for item in CIPHER_CATALOG}
TLS13_CIPHERSUITE_NAMES = {item["name"] for item in TLS13_CIPHERSUITE_CATALOG}
ECDH_CURVE_NAMES = {item["name"] for item in ECDH_CURVE_CATALOG}

_NAME_RE = re.compile(r"^[a-zA-Z0-9._-]{3,64}$")
_TIMEOUT_RE = re.compile(r"^\d+[smhd]$")

_ALL_TLS13_SUITES = [item["name"] for item in TLS13_CIPHERSUITE_CATALOG]
_DEFAULT_CURVES = ["X25519", "prime256v1", "secp384r1"]

_STRONG_ECDHE_AEAD = [
    "ECDHE-ECDSA-AES256-GCM-SHA384",
    "ECDHE-RSA-AES256-GCM-SHA384",
    "ECDHE-ECDSA-CHACHA20-POLY1305",
    "ECDHE-RSA-CHACHA20-POLY1305",
    "ECDHE-ECDSA-AES128-GCM-SHA256",
    "ECDHE-RSA-AES128-GCM-SHA256",
]

_RECOMMENDED_AEAD = [
    "ECDHE-ECDSA-AES128-GCM-SHA256",
    "ECDHE-RSA-AES128-GCM-SHA256",
    "ECDHE-ECDSA-AES256-GCM-SHA384",
    "ECDHE-RSA-AES256-GCM-SHA384",
    "ECDHE-ECDSA-CHACHA20-POLY1305",
    "ECDHE-RSA-CHACHA20-POLY1305",
    "DHE-RSA-AES128-GCM-SHA256",
    "DHE-RSA-AES256-GCM-SHA384",
]

DEFAULT_TLS_PROFILE_NAME = "default-recommended-12-13-v1"

DEFAULT_TLS_PROFILES: List[Dict[str, Any]] = [
    {
        "name": "default-modern-13-v1",
        "description": "TLS 1.3 only with AEAD ciphersuites and modern ECDH curves (maximum security).",
        "security_level": "modern",
        "protocols": ["TLSv1.3"],
        "ciphers": [],
        "tls13_ciphersuites": list(_ALL_TLS13_SUITES),
        "ecdh_curves": list(_DEFAULT_CURVES),
        "prefer_server_ciphers": False,
        "session_tickets": False,
        "session_timeout": "10m",
        "ocsp_stapling": False,
        "builtin": True,
        "is_default": False,
    },
    {
        "name": "default-strict-12-13-v1",
        "description": "TLS 1.2 and 1.3 using only strong ECDHE AEAD ciphers with server preference enforced.",
        "security_level": "strict",
        "protocols": ["TLSv1.2", "TLSv1.3"],
        "ciphers": list(_STRONG_ECDHE_AEAD),
        "tls13_ciphersuites": list(_ALL_TLS13_SUITES),
        "ecdh_curves": ["X25519", "secp384r1", "prime256v1"],
        "prefer_server_ciphers": True,
        "session_tickets": False,
        "session_timeout": "10m",
        "ocsp_stapling": False,
        "builtin": True,
        "is_default": False,
    },
    {
        "name": "default-recommended-12-13-v1",
        "description": "Recommended default profile with TLS 1.2/1.3 and AEAD-only ciphers (no CBC/SHA-1).",
        "security_level": "recommended",
        "protocols": ["TLSv1.2", "TLSv1.3"],
        "ciphers": list(_RECOMMENDED_AEAD),
        "tls13_ciphersuites": list(_ALL_TLS13_SUITES),
        "ecdh_curves": list(_DEFAULT_CURVES),
        "prefer_server_ciphers": False,
        "session_tickets": False,
        "session_timeout": "10m",
        "ocsp_stapling": False,
        "builtin": True,
        "is_default": True,
    },
    {
        "name": "default-compatible-cipher-v1",
        "description": "TLS 1.2/1.3 prioritizing AEAD ciphers with CBC SHA-256/384 fallback for older clients.",
        "security_level": "compatible",
        "protocols": ["TLSv1.2", "TLSv1.3"],
        "ciphers": list(_RECOMMENDED_AEAD)
        + [
            "ECDHE-ECDSA-AES128-SHA256",
            "ECDHE-RSA-AES128-SHA256",
            "ECDHE-ECDSA-AES256-SHA384",
            "ECDHE-RSA-AES256-SHA384",
            "DHE-RSA-AES128-SHA256",
            "DHE-RSA-AES256-SHA256",
        ],
        "tls13_ciphersuites": list(_ALL_TLS13_SUITES),
        "ecdh_curves": list(_DEFAULT_CURVES),
        "prefer_server_ciphers": True,
        "session_tickets": False,
        "session_timeout": "10m",
        "ocsp_stapling": False,
        "builtin": True,
        "is_default": False,
    },
    {
        "name": "default-legacy-compatible-v1",
        "description": "Maximum legacy compatibility including TLS 1.0/1.1, CBC, SHA-1, and RSA key exchange.",
        "security_level": "legacy",
        "protocols": ["TLSv1", "TLSv1.1", "TLSv1.2", "TLSv1.3"],
        "ciphers": list(_STRONG_ECDHE_AEAD)
        + [
            "ECDHE-ECDSA-AES256-SHA384",
            "ECDHE-RSA-AES256-SHA384",
            "ECDHE-ECDSA-AES128-SHA256",
            "ECDHE-RSA-AES128-SHA256",
            "ECDHE-RSA-AES256-SHA",
            "ECDHE-RSA-AES128-SHA",
            "DHE-RSA-AES256-SHA256",
            "DHE-RSA-AES128-SHA256",
            "DHE-RSA-AES256-SHA",
            "DHE-RSA-AES128-SHA",
            "AES256-GCM-SHA384",
            "AES128-GCM-SHA256",
            "AES256-SHA256",
            "AES128-SHA256",
            "AES256-SHA",
            "AES128-SHA",
        ],
        "tls13_ciphersuites": list(_ALL_TLS13_SUITES),
        "ecdh_curves": list(_DEFAULT_CURVES),
        "prefer_server_ciphers": True,
        "session_tickets": False,
        "session_timeout": "10m",
        "ocsp_stapling": False,
        "builtin": True,
        "is_default": False,
    },
]


def _dedupe_preserve_order(items: List[str]) -> List[str]:
    seen = set()
    result = []
    for item in items:
        if item not in seen:
            seen.add(item)
            result.append(item)
    return result


def has_weak_algorithms(protocols: List[str], ciphers: List[str]) -> bool:
    """Returns True if deprecated protocols or weak ciphers are configured."""
    proto_set = set(protocols or [])
    if "TLSv1" in proto_set or "TLSv1.1" in proto_set:
        return True
    for cipher in ciphers or []:
        meta = CIPHER_MAP.get(cipher)
        if meta and meta.get("strength") == "weak":
            return True
    return False


def compute_security_level(
    protocols: List[str],
    ciphers: List[str],
    prefer_server_ciphers: bool = False,
) -> str:
    """Deterministically classifies a TLS profile security posture."""
    proto_set = set(protocols or [])
    if "TLSv1" in proto_set or "TLSv1.1" in proto_set:
        return "legacy"
    if proto_set == {"TLSv1.3"}:
        return "modern"

    cipher_list = ciphers or []
    strengths = [CIPHER_MAP[c]["strength"] for c in cipher_list if c in CIPHER_MAP]

    if any(c.endswith("-SHA") or c.startswith("AES") for c in cipher_list):
        return "legacy"
    if any(s == "weak" for s in strengths):
        return "compatible"
    if (
        cipher_list
        and all(s == "strong" for s in strengths)
        and prefer_server_ciphers
    ):
        return "strict"
    return "recommended"


def get_tls_catalog() -> Dict[str, Any]:
    """Returns the supported TLS protocol, cipher, curve, and timeout catalog."""
    return {
        "protocols": PROTOCOL_CATALOG,
        "ciphers": CIPHER_CATALOG,
        "tls13_ciphersuites": TLS13_CIPHERSUITE_CATALOG,
        "ecdh_curves": ECDH_CURVE_CATALOG,
        "session_timeouts": SESSION_TIMEOUT_OPTIONS,
    }


class TlsProfileSchema(Schema):
    class Meta:
        unknown = EXCLUDE

    _id = fields.Integer()
    name = fields.String(required=True)
    description = fields.String(allow_none=True, load_default="", dump_default="")
    security_level = fields.String(
        allow_none=True, load_default="recommended", dump_default="recommended"
    )
    protocols = fields.List(fields.String(), required=True)
    ciphers = fields.List(
        fields.String(), allow_none=True, load_default=list, dump_default=list
    )
    tls13_ciphersuites = fields.List(
        fields.String(), allow_none=True, load_default=list, dump_default=list
    )
    ecdh_curves = fields.List(
        fields.String(), allow_none=True, load_default=list, dump_default=list
    )
    prefer_server_ciphers = fields.Boolean(
        allow_none=True, load_default=False, dump_default=False
    )
    session_tickets = fields.Boolean(
        allow_none=True, load_default=False, dump_default=False
    )
    session_timeout = fields.String(
        allow_none=True, load_default="10m", dump_default="10m"
    )
    ocsp_stapling = fields.Boolean(
        allow_none=True, load_default=False, dump_default=False
    )
    builtin = fields.Boolean(allow_none=True, load_default=False, dump_default=False)
    is_default = fields.Boolean(allow_none=True, load_default=False, dump_default=False)
    has_weak_ciphers = fields.Boolean(dump_only=True)
    in_use = fields.Integer(dump_only=True)

    @validates_schema
    def validate_profile(self, data, **kwargs):
        errors: Dict[str, List[str]] = {}

        if "name" in data:
            name = str(data.get("name") or "").strip()
            if not _NAME_RE.match(name):
                errors["name"] = [
                    "Name must be 3-64 characters and contain only letters, numbers, '.', '_' or '-'."
                ]

        if "protocols" in data:
            protocols = [str(p).strip() for p in (data.get("protocols") or []) if str(p).strip()]
            if not protocols:
                errors["protocols"] = ["At least one TLS protocol must be selected."]
            else:
                invalid_protos = [p for p in protocols if p not in PROTOCOL_NAMES]
                if invalid_protos:
                    errors["protocols"] = [
                        f"Unsupported protocol(s): {', '.join(invalid_protos)}"
                    ]

            has_pre_13 = any(p != "TLSv1.3" for p in protocols)
            ciphers = [str(c).strip() for c in (data.get("ciphers") or []) if str(c).strip()]
            if has_pre_13 and not ciphers:
                errors["ciphers"] = [
                    "At least one cipher is required when TLS 1.2 or earlier is enabled."
                ]
            else:
                invalid_ciphers = [c for c in ciphers if c not in CIPHER_MAP]
                if invalid_ciphers:
                    errors["ciphers"] = [
                        f"Unsupported cipher(s): {', '.join(invalid_ciphers)}"
                    ]
        elif "ciphers" in data and data.get("ciphers"):
            ciphers = [str(c).strip() for c in data.get("ciphers") if str(c).strip()]
            invalid_ciphers = [c for c in ciphers if c not in CIPHER_MAP]
            if invalid_ciphers:
                errors["ciphers"] = [
                    f"Unsupported cipher(s): {', '.join(invalid_ciphers)}"
                ]

        if "tls13_ciphersuites" in data and data.get("tls13_ciphersuites"):
            suites = [str(s).strip() for s in data.get("tls13_ciphersuites") if str(s).strip()]
            invalid_suites = [s for s in suites if s not in TLS13_CIPHERSUITE_NAMES]
            if invalid_suites:
                errors["tls13_ciphersuites"] = [
                    f"Unsupported TLS 1.3 ciphersuite(s): {', '.join(invalid_suites)}"
                ]

        if "ecdh_curves" in data and data.get("ecdh_curves"):
            curves = [str(c).strip() for c in data.get("ecdh_curves") if str(c).strip()]
            invalid_curves = [c for c in curves if c not in ECDH_CURVE_NAMES]
            if invalid_curves:
                errors["ecdh_curves"] = [
                    f"Unsupported ECDH curve(s): {', '.join(invalid_curves)}"
                ]

        if "session_timeout" in data and data.get("session_timeout") is not None:
            timeout = str(data.get("session_timeout")).strip()
            if not _TIMEOUT_RE.match(timeout):
                errors["session_timeout"] = [
                    "Session timeout must match a duration format such as 5m, 10m, 1h, or 300s."
                ]

        if errors:
            raise ValidationError(errors)

    @post_load
    def normalize_profile(self, data, **kwargs):
        if "name" in data and data["name"] is not None:
            data["name"] = str(data["name"]).strip()
        if "description" in data:
            data["description"] = str(data.get("description") or "").strip()

        if "protocols" in data:
            data["protocols"] = _dedupe_preserve_order(
                [str(p).strip() for p in (data.get("protocols") or []) if str(p).strip()]
            )

        if "ciphers" in data:
            data["ciphers"] = _dedupe_preserve_order(
                [str(c).strip() for c in (data.get("ciphers") or []) if str(c).strip()]
            )

        protocols = data.get("protocols") or []
        if "TLSv1.3" in protocols:
            raw_suites = data.get("tls13_ciphersuites") or []
            suites = _dedupe_preserve_order(
                [str(s).strip() for s in raw_suites if str(s).strip()]
            )
            data["tls13_ciphersuites"] = suites if suites else list(_ALL_TLS13_SUITES)
        elif "tls13_ciphersuites" in data or "protocols" in data:
            data["tls13_ciphersuites"] = []

        raw_curves = data.get("ecdh_curves") or []
        curves = _dedupe_preserve_order(
            [str(c).strip() for c in raw_curves if str(c).strip()]
        )
        data["ecdh_curves"] = curves if curves else list(_DEFAULT_CURVES)

        if "session_timeout" in data:
            data["session_timeout"] = str(data.get("session_timeout") or "10m").strip()

        if "protocols" in data:
            data["security_level"] = compute_security_level(
                data.get("protocols") or [],
                data.get("ciphers") or [],
                bool(data.get("prefer_server_ciphers")),
            )

        return data


class TlsProfileRefSchema(TlsProfileSchema):
    """Reference/embedded schema for TlsProfile inside ServiceSchema (allows {_id} or {name} on load)."""

    name = fields.String(required=False)
    protocols = fields.List(fields.String(), required=False)
