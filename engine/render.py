import base64
import codecs
import glob
import io
import os
import re
import shutil
import zipfile
from typing import Optional

from jinja2 import Environment, FileSystemLoader
from api.middleware.logging_manager import logger

import config
from api.repository.seclang_repository import RuleCategoryDao, RuleDao
from api.model.config_model import is_ipxa_enabled
from api.model.route_model import RouteType
from api.model.tls_profile_model import (
    CIPHER_MAP,
    DEFAULT_TLS_PROFILES,
    DEFAULT_TLS_PROFILE_NAME,
    ECDH_CURVE_NAMES,
    PROTOCOL_NAMES,
    TLS13_CIPHERSUITE_NAMES,
)
from api.services.feed_service import FeedService

_TLS_TIMEOUT_RE = re.compile(r"^\d+[smhd]$")
_FROM_FILE_RE = re.compile(r"@(?:pmFromFile|ipMatchFromFile|pmf)\s+([^\s\"']+)", re.IGNORECASE)


def _remove_file(file_path: str) -> None:
    """Removes a file safely if it exists, logging an error on failure."""
    try:
        if os.path.exists(file_path):
            os.remove(file_path)
    except Exception:
        logger.error(f"Error removing file {file_path}")


def _render_template_to_file(
    env: Environment, template_name: str, output_path: str, context: dict
) -> None:
    """Renders a Jinja2 template with the given context and writes it to output_path."""
    template_content = env.get_template(template_name).render(context)
    # Collapse multiple consecutive blank lines into a single blank line while preserving indentation
    template_content = re.sub(r"\n[ \t]*\n([ \t]*\n)+", "\n\n", template_content)
    os.makedirs(os.path.dirname(output_path), exist_ok=True)
    with open(output_path, "w") as f:
        f.write(template_content)


def _generate_trusted_ips(output_dir):
    with FeedService() as ipxa_feed:
        try:
            ipsets = ipxa_feed.get_by_type("bypass")
            os.makedirs(output_dir, exist_ok=True)
            for ipset in ipsets:
                with open(f"{output_dir}/IPSET-{ipset['name']}.data", "w") as f:
                    f.write(ipset["data"])
        except Exception as e:
            logger.error(f"Error generating trusted ips: {e}")


def clean(data, output_dir=config.BASE_PATH, test=False):
    """Removes generated Nginx configurations, certificates, and service files."""
    conf_dir = (
        f"{output_dir}/nginx/conf/tests" if test else f"{output_dir}/nginx/enabled/conf"
    )
    logger.info(f"[{output_dir}] - Cleanup (test={test})")
    if test:
        for pattern in [
            f"{output_dir}/keystore/test-*",
            f"{output_dir}/static/test-*",
            f"{conf_dir}/*",
            f"{output_dir}/modsec/coreruleset/test-BASE-CRS.policy",
            f"{output_dir}/modsec/coreruleset/test-SENSOR-*.policy",
        ]:
            # logger.info(f"[{output_dir}] - [MUST ENABLE] Cleanup pattern: {pattern}")
            for file_path in glob.glob(pattern):
                if os.path.isdir(file_path):
                    shutil.rmtree(file_path, ignore_errors=True)
                else:
                    _remove_file(file_path)
    else:
        files = [
            f"{conf_dir}/mime.types",
            f"{conf_dir}/uwsgi_params",
            f"{conf_dir}/fastcgi_params",
            f"{conf_dir}/scgi_params",
            f"{conf_dir}/upstreams.conf",
            f"{conf_dir}/fastcgi.conf",
            f"{conf_dir}/nginx.conf",
        ]
        for f in files:
            _remove_file(f)

        for pattern in [
            f"{output_dir}/keystore/*",
            f"{output_dir}/static/*",
            f"{conf_dir}/service-*.conf",
        ]:
            for file_path in glob.glob(pattern):
                if not os.path.basename(file_path).startswith("test-"):
                    if os.path.isdir(file_path):
                        shutil.rmtree(file_path, ignore_errors=True)
                    else:
                        _remove_file(file_path)


def _decode_zip_content(content) -> Optional[bytes]:
    """Decodes upstream zip payload from bytes, hex string, or base64 string."""
    if not content:
        return None
    if isinstance(content, (bytes, bytearray, memoryview)):
        return bytes(content)
    if isinstance(content, str):
        s = content.strip()
        if not s:
            return None
        if s.startswith("\\x") or s.startswith("\\X"):
            try:
                return bytes.fromhex(s[2:])
            except ValueError:
                pass
        if "\\x" in s or s.startswith("PK"):
            try:
                raw = codecs.decode(s, "unicode_escape").encode("latin-1")
                if raw.startswith(b"PK"):
                    return raw
            except Exception:
                pass
        try:
            return base64.b64decode(s, validate=True)
        except Exception:
            try:
                return base64.b64decode(s)
            except Exception:
                return None
    return None


def _extract_static_upstreams(output_dir: str, prefix: str, upstreams: list) -> None:
    """Extracts zip payloads for static upstreams into output_dir/static/<prefix><render_name>."""
    static_base = f"{output_dir}/static"
    os.makedirs(static_base, exist_ok=True)
    for u in upstreams:
        if str(u.get("type") or "").lower() != "static":
            continue
        raw_zip = _decode_zip_content(u.get("content"))
        if not raw_zip:
            logger.warning(f"Static upstream {u.get('name')} has no zip content")
            continue
        dest_dir = os.path.realpath(os.path.join(static_base, f"{prefix}{u['render_name']}"))
        shutil.rmtree(dest_dir, ignore_errors=True)
        os.makedirs(dest_dir, exist_ok=True)
        try:
            with zipfile.ZipFile(io.BytesIO(raw_zip), "r") as zf:
                for info in zf.infolist():
                    if info.is_dir():
                        continue
                    # Skip symlinks (POSIX mode 0o120000) and path traversal entries
                    if ((info.external_attr >> 16) & 0o170000) == 0o120000:
                        continue
                    target_path = os.path.realpath(os.path.join(dest_dir, info.filename))
                    if target_path != dest_dir and not target_path.startswith(dest_dir + os.sep):
                        logger.warning(
                            f"Skipping unsafe zip entry {info.filename} in static upstream {u.get('name')}"
                        )
                        continue
                    os.makedirs(os.path.dirname(target_path), exist_ok=True)
                    with zf.open(info, "r") as src, open(target_path, "wb") as dst:
                        shutil.copyfileobj(src, dst)
            u["_static_root"] = dest_dir
            logger.info(f"[{output_dir}] - Extracted static upstream {u.get('name')} to {dest_dir}")
        except zipfile.BadZipFile as e:
            logger.error(f"Invalid zip payload for static upstream {u.get('name')}: {e}")
            shutil.rmtree(dest_dir, ignore_errors=True)


def _generate_certificates(
    env: Environment, output_dir: str, prefix: str, certificates: list
) -> None:
    """Generates certificate (.crt) and private key (.key) files in the keystore directory."""
    os.makedirs(f"{output_dir}/keystore/", exist_ok=True)
    logger.info(f"[{output_dir}] - Generate keystore")
    for crt in certificates:
        _render_template_to_file(
            env,
            "certificate.j2",
            f"{output_dir}/keystore/{prefix}{crt['name']}.crt",
            {
                "name": crt["name"],
                "subjects": crt["subjects"],
                "chain": crt["chain"],
                "content": crt["certificate"],
                "not_after": crt["not_after"],
            },
        )

        _render_template_to_file(
            env,
            "certificate.j2",
            f"{output_dir}/keystore/{prefix}{crt['name']}.key",
            {
                "name": crt["name"],
                "subjects": crt["subjects"],
                "content": crt["private_key"],
                "not_after": crt["not_after"],
            },
        )


def _extract_rule_ids(rules: list) -> set:
    """Extracts unique integer ModSecurity rule IDs from rule dictionaries."""
    rule_ids = set()
    for r in rules or []:
        if not isinstance(r, dict):
            continue
        code = r.get("code")
        if isinstance(code, int):
            rule_ids.add(code)
        elif isinstance(code, str) and code.strip().isdigit():
            rule_ids.add(int(code.strip()))
        raw = r.get("raw")
        if isinstance(raw, str) and raw:
            for match in re.findall(r"\bid\s*:\s*(\d+)\b", raw):
                rule_ids.add(int(match))
    return rule_ids


def _compress_rule_ids(rule_ids) -> list:
    """Collapses strictly consecutive integer rule IDs into 'start-end' tokens."""
    sorted_ids = sorted(set(int(x) for x in rule_ids))
    if not sorted_ids:
        return []
    tokens = []
    start = prev = sorted_ids[0]
    for rid in sorted_ids[1:]:
        if rid == prev + 1:
            prev = rid
            continue
        tokens.append(str(start) if start == prev else f"{start}-{prev}")
        start = prev = rid
    tokens.append(str(start) if start == prev else f"{start}-{prev}")
    return tokens


def _chunk_remove_id_lines(tokens: list, chunk_size: int = 20) -> list:
    """Groups SecRuleRemoveById tokens into space-separated lines."""
    return [
        " ".join(tokens[i:i + chunk_size])
        for i in range(0, len(tokens), chunk_size)
    ]


def _extract_rule_attachments(rules: list) -> dict:
    """Extracts {filename: content} for rules that carry an inline attachment."""
    attachments = {}
    for idx, r in enumerate(rules, 1):
        if not isinstance(r, dict):
            continue
        att_content = r.get("attachment")
        if att_content is None or str(att_content) == "":
            continue
        raw_text = str(r.get("raw") or "")
        match = _FROM_FILE_RE.search(raw_text)
        att_name = ""
        if match:
            candidate = os.path.basename(match.group(1).strip())
            if candidate and candidate not in (".", ".."):
                att_name = candidate
        if not att_name:
            att_name = f"rule-{r.get('code') or r.get('_id') or idx}.data"
        attachments[att_name] = str(att_content)
    return attachments


def _load_ordered_categories(data: dict) -> list:
    """Loads rule categories ordered by seq once, including concatenated raw text and rule IDs."""
    categories = []
    snapshot_cats = data.get("categories")
    if isinstance(snapshot_cats, list):
        ordered_snapshot = sorted(
            snapshot_cats,
            key=lambda item: (item.get("seq") is None, item.get("seq") or 0),
        )
        for c in ordered_snapshot:
            c_copy = dict(c)
            rules = c_copy.get("rules") or []
            c_copy["rules_text"] = "\n\n".join(
                r["raw"].strip()
                for r in rules
                if isinstance(r, dict) and r.get("raw") and r["raw"].strip()
            ) + "\n"
            c_copy["rule_ids"] = _extract_rule_ids(rules)
            c_copy["attachments"] = _extract_rule_attachments(rules)
            categories.append(c_copy)
    else:
        with RuleCategoryDao() as dao:
            ordered_cats = dao.get_all(order_by="seq")
            with RuleDao() as rule_dao:
                for c in ordered_cats["data"]:
                    c_copy = dict(c)
                    rules = rule_dao.get_by_category(c["_id"])
                    c_copy["rules_text"] = "\n\n".join(
                        r["raw"].strip()
                        for r in rules
                        if r.get("raw") and r["raw"].strip()
                    ) + "\n"
                    c_copy["rule_ids"] = _extract_rule_ids(rules)
                    c_copy["attachments"] = _extract_rule_attachments(rules)
                    categories.append(c_copy)
    return categories


def _sensor_category_names(sensor: dict) -> set:
    return {
        cat if isinstance(cat, str) else (cat.get("name") or cat.get("_id"))
        for cat in sensor.get("categories", [])
    }


def _generate_sensors(
    env: Environment, output_dir: str, data: dict, test: bool
) -> None:
    """Compiles shared base CRS policy once at http level and generates lightweight per-sensor overrides."""
    logger.info(f"[{output_dir}] - Generate sensor")
    prefix = "test-" if test else ""

    sensors = data.get("sensors") or []
    if not sensors:
        data["base_modsec_policy_file"] = None
        return

    conf = data.get("config") or {}
    ipxa = conf.get("ipxa") if isinstance(conf, dict) else {}
    ipxa = ipxa or {}

    all_sensor_cats = set()
    for sensor in sensors:
        all_sensor_cats |= _sensor_category_names(sensor)

    ordered_categories = _load_ordered_categories(data)
    base_categories = [
        c for c in ordered_categories
        if bool(c.get("system")) or c.get("name") in all_sensor_cats
    ]

    coreruleset_dir = f"{output_dir}/modsec/coreruleset"
    os.makedirs(coreruleset_dir, exist_ok=True)
    for c in base_categories:
        for att_name, att_content in (c.get("attachments") or {}).items():
            att_path = os.path.join(coreruleset_dir, att_name)
            with open(att_path, "w", encoding="utf-8") as f:
                f.write(att_content)

    base_policy_path = f"{coreruleset_dir}/{prefix}BASE-CRS.policy"
    _render_template_to_file(
        env,
        "modsec/modsec_base.j2",
        base_policy_path,
        {
            "config": conf,
            "categories": [
                {"name": c["name"], "rules": c["rules_text"]}
                for c in base_categories
            ],
        },
    )
    data["base_modsec_policy_file"] = base_policy_path

    os.makedirs(f"{config.LUA_LIBS_PATH}/nxguard/sensors", exist_ok=True)
    for sensor in sensors:
        sensor_name = sensor["render_name"]
        security = sensor.get("security") or {}
        geo_codes = security.get("geo_codes") or []
        reputation = security.get("reputation") or []
        trusted = security.get("trusted") or []

        if is_ipxa_enabled(ipxa):
            sensor.update(
                {
                    "ipxa_enabled": True,
                    "ipxa_url": ipxa.get("url"),
                    "ipxa_key": ipxa.get("key"),
                    "blq_geo": ",".join(geo_codes),
                    "blq_rbl": ",".join(reputation),
                    "trusted": ",".join(trusted),
                }
            )
            _render_template_to_file(
                env,
                "lua/sensor.lua",
                f"{config.LUA_LIBS_PATH}/nxguard/sensors/{sensor_name}.lua",
                sensor,
            )
        else:
            sensor["ipxa_enabled"] = False

        exclusions = sensor.get("exclusion") or sensor.get("exclusions") or []
        if isinstance(exclusions, str):
            exclusions = [x.strip() for x in exclusions.split(",") if x.strip()]
        explicit_exclusion_ids = {
            int(str(x).strip())
            for x in exclusions
            if str(x).strip().isdigit()
        }

        sensor_cats = _sensor_category_names(sensor)
        enabled_ids = set()
        disabled_ids = set()
        for c in base_categories:
            if bool(c.get("system")) or c.get("name") in sensor_cats:
                enabled_ids |= c["rule_ids"]
            else:
                disabled_ids |= c["rule_ids"]

        final_remove_ids = (disabled_ids - enabled_ids) | explicit_exclusion_ids
        remove_id_lines = _chunk_remove_id_lines(_compress_rule_ids(final_remove_ids))

        trusted_ipsets = []
        for t in trusted:
            if os.path.exists(f"{output_dir}/modsec/coreruleset/IPSET-{t}.data"):
                trusted_ipsets.append(t)
            else:
                logger.warning(
                    f"Trusted ipset {t} not found for sensor {sensor['name']}"
                )

        sensor.update(
            {
                "render_name": sensor_name,
                "inbound_anomaly_score_threshold": sensor["inspection"]["score"][
                    "inbound"
                ],
                "outbound_anomaly_score_threshold": sensor["inspection"]["score"][
                    "outbound"
                ],
                "paranoia_level": sensor["inspection"]["level"],
                "remove_id_lines": remove_id_lines,
                "trusted_ipsets": trusted_ipsets,
            }
        )

        _render_template_to_file(
            env,
            "modsec/modsec_sensor.j2",
            f"{output_dir}/modsec/coreruleset/{prefix}SENSOR-{sensor_name}.policy",
            sensor,
        )


def _normalize_name_for_render(item: dict) -> str:
    """Normalizes item name to lowercase with _id suffix if present."""
    name = str(item.get("name") or "").strip().lower()
    _id = item.get("_id")
    if _id is not None and str(_id).strip():
        _id_str = str(_id).strip()
        if not name.endswith(f"_{_id_str}"):
            name = f"{name}_{_id_str}"
    return name


def _normalize_entities(data: dict) -> None:
    """Normalizes names in services, upstreams, and sensors to lowercase with _id suffix for rendering."""
    for key in ["services", "upstreams", "sensors"]:
        if key in data and isinstance(data[key], list):
            for item in data[key]:
                if isinstance(item, dict):
                    item["render_name"] = _normalize_name_for_render(item)
                    if key == "services":
                        sans = item.get("sans")
                        if isinstance(sans, list):
                            item["sans"] = list(
                                dict.fromkeys(
                                    str(s).strip() for s in sans if str(s).strip()
                                )
                            )
                    if key == "upstreams":
                        persist = item.get("persist")
                        if isinstance(persist, dict) and persist.get("type") == "COOKIE":
                            cookie_name = persist.get("cookie_name") or "LB_X_NxGuard"
                            persist["cookie_var"] = cookie_name.replace("-", "_")


def __resolve_sensor_by_name(sensor_name, data):
    if not sensor_name:
        return None
    sensors = data.get("sensors", [])
    for s in sensors:
        if isinstance(sensor_name, dict):
            ref_id = sensor_name.get("_id") or sensor_name.get("id")
            if ref_id is not None and str(s.get("_id")) == str(ref_id):
                return s
            name = sensor_name.get("name")
        else:
            name = sensor_name
            if name is not None and str(s.get("_id")) == str(name):
                return s

        if name:
            name_str = str(name).strip()
            if (
                s.get("name") == name_str
                or s.get("render_name") == name_str
                or str(s.get("name", "")).lower() == name_str.lower()
                or s.get("render_name")
                == _normalize_name_for_render({"name": name_str, "_id": s.get("_id")})
            ):
                return s
    logger.warning(
        f"__resolve_sensor_by_name: {sensor_name} not found in {data.get('sensors', [])}"
    )
    return None


def __resolve_upstream_by_name(upstream_name, data):
    if not upstream_name:
        return None
    upstreams = data.get("upstreams", [])
    for u in upstreams:
        if isinstance(upstream_name, dict):
            ref_id = upstream_name.get("_id") or upstream_name.get("id")
            if ref_id is not None and str(u.get("_id")) == str(ref_id):
                return u
            name = upstream_name.get("name")
        else:
            name = upstream_name
            if name is not None and str(u.get("_id")) == str(name):
                return u

        if name:
            name_str = str(name).strip()
            if (
                u.get("name") == name_str
                or u.get("render_name") == name_str
                or str(u.get("name", "")).lower() == name_str.lower()
                or u.get("render_name")
                == _normalize_name_for_render({"name": name_str, "_id": u.get("_id")})
            ):
                return u
    logger.warning(
        f"__resolve_upstream_by_name: {upstream_name} not found in {data.get('upstreams', [])}"
    )
    return None


def _escape_nginx_double_quoted(expr: str) -> str:
    """Escapes unescaped double quotes for an NGINX double-quoted directive token."""
    return re.sub(r'(?<!\\)"', r'\"', expr)


def _build_location_regex(paths) -> Optional[str]:
    """Consolidates route paths into a single PCRE2 branch-reset regex preserving $1."""
    if not paths:
        return None
    raw_list = [paths] if isinstance(paths, str) else list(paths)
    clean_paths = list(
        dict.fromkeys(str(p).strip() for p in raw_list if p is not None and str(p).strip())
    )
    if not clean_paths:
        return None

    if len(clean_paths) == 1:
        single = clean_paths[0]
        if any(ch.isspace() or ch in '{};"' for ch in single):
            return f'"{_escape_nginx_double_quoted(single)}"'
        return single

    branches = "|".join(f"(?:{p})" for p in clean_paths)
    combined = f"(?|{branches})"
    return f'"{_escape_nginx_double_quoted(combined)}"'


def __resolve_tls_profile(service: dict, data: dict) -> dict:
    """Resolves the effective TLS profile for a service from configured profiles or built-in default."""
    profiles = data.get("tls_profiles") or []
    tp_ref = service.get("tls_profile")
    tp_id = service.get("tls_profile_id")

    if isinstance(tp_ref, dict):
        ref_id = tp_ref.get("_id") or tp_ref.get("id")
        ref_name = tp_ref.get("name")
        for p in profiles:
            if ref_id is not None and str(p.get("_id")) == str(ref_id):
                return p
            if ref_name and p.get("name") == ref_name:
                return p
        if tp_ref.get("protocols"):
            return tp_ref
    elif tp_ref is not None:
        for p in profiles:
            if str(p.get("_id")) == str(tp_ref) or p.get("name") == str(tp_ref):
                return p

    if tp_id is not None:
        for p in profiles:
            if str(p.get("_id")) == str(tp_id):
                return p

    for p in profiles:
        if p.get("is_default") or p.get("name") == DEFAULT_TLS_PROFILE_NAME:
            return p

    for p in DEFAULT_TLS_PROFILES:
        if p.get("name") == DEFAULT_TLS_PROFILE_NAME:
            return p

    return DEFAULT_TLS_PROFILES[0]


def _build_ssl_context(profile: dict) -> dict:
    """Validates and formats TLS profile fields into safe NGINX directives."""
    raw_protocols = profile.get("protocols") or []
    valid_protocols = list(
        dict.fromkeys(p for p in raw_protocols if isinstance(p, str) and p in PROTOCOL_NAMES)
    )
    if not valid_protocols:
        valid_protocols = ["TLSv1.2", "TLSv1.3"]

    has_pre_13 = any(p != "TLSv1.3" for p in valid_protocols)
    raw_ciphers = profile.get("ciphers") or []
    valid_ciphers = list(
        dict.fromkeys(c for c in raw_ciphers if isinstance(c, str) and c in CIPHER_MAP)
    )
    ssl_ciphers_str = ":".join(valid_ciphers) if (has_pre_13 and valid_ciphers) else ""

    raw_tls13 = profile.get("tls13_ciphersuites") or []
    valid_tls13 = list(
        dict.fromkeys(
            s for s in raw_tls13 if isinstance(s, str) and s in TLS13_CIPHERSUITE_NAMES
        )
    )
    ssl_tls13_ciphersuites_str = (
        ":".join(valid_tls13) if ("TLSv1.3" in valid_protocols and valid_tls13) else ""
    )

    raw_curves = profile.get("ecdh_curves") or []
    valid_curves = list(
        dict.fromkeys(c for c in raw_curves if isinstance(c, str) and c in ECDH_CURVE_NAMES)
    )
    if not valid_curves:
        valid_curves = ["X25519", "prime256v1", "secp384r1"]

    raw_timeout = str(profile.get("session_timeout") or "10m").strip()
    session_timeout = raw_timeout if _TLS_TIMEOUT_RE.match(raw_timeout) else "10m"

    return {
        "ssl_protocols_str": " ".join(valid_protocols),
        "ssl_ciphers_str": ssl_ciphers_str,
        "ssl_tls13_ciphersuites_str": ssl_tls13_ciphersuites_str,
        "ssl_prefer_server_ciphers_str": (
            "on" if profile.get("prefer_server_ciphers") else "off"
        ),
        "ssl_ecdh_curve_str": ":".join(valid_curves),
        "ssl_session_tickets_str": "on" if profile.get("session_tickets") else "off",
        "ssl_session_timeout_str": session_timeout,
        "ssl_stapling_str": "on" if profile.get("ocsp_stapling") else "off",
    }


def _generate_services(
    env: Environment, output_dir: str, conf_dir: str, test: bool, data: dict
) -> None:
    """Generates Nginx configuration files for each defined service."""
    logger.info(f"[{output_dir}] - Generate Services")
    prefix = "test-" if test else ""
    for service in data["services"]:
        if not service.get("active"):
            continue
        svc_name = service["render_name"]
        service.update(
            {
                "BASE_PATH": config.BASE_PATH,
                "IS_TEST": test,
                "config": data["config"],
            }
        )
        os.makedirs(f"{output_dir}/cache/{svc_name}", exist_ok=True)
        service_path = f"{conf_dir}/service-{svc_name}.conf"
        logger.info(f"[{output_dir}] - Generate {service_path}")
        for b in service.get("bindings", []):
            if b["protocol"] == "HTTPS":
                service.update({"ssl_enable": True})

        if service.get("ssl_enable"):
            tls_profile = __resolve_tls_profile(service, data)
            service.update(_build_ssl_context(tls_profile))

        has_sensor = False
        for r in service.get("routes", []):
            r["location_regex"] = _build_location_regex(r.get("paths"))
            if r["type"] in (RouteType.UPSTREAM, RouteType.STATIC):
                r["upstream"] = __resolve_upstream_by_name(r.get("upstream"), data)
                if (
                    r["upstream"]
                    and str(r["upstream"].get("type") or "").lower() == "static"
                    and r["upstream"].get("_static_root")
                ):
                    existing_static = (
                        r.get("static") if isinstance(r.get("static"), dict) else {}
                    )
                    r["static"] = {
                        "root": r["upstream"]["_static_root"],
                        "index": existing_static.get("index")
                        or r["upstream"].get("index")
                        or "index.html",
                        "try_files": existing_static.get("try_files")
                        or "$uri $uri/ =404",
                    }
            if r["type"] == RouteType.REDIRECT:
                r.update({"upstream": None})

            if "sensor" in r and r.get("sensor"):
                sensor = __resolve_sensor_by_name(r["sensor"], data)
                if sensor:
                    has_sensor = True
                    sensor_name = sensor["render_name"]
                    r.update(
                        {
                            "sensor": sensor,
                            "route_policy_file": f"{output_dir}/modsec/conf/{prefix}ROUTE-{svc_name}.{r['name']}.policy",
                            "sensor_policy_file": f"{output_dir}/modsec/coreruleset/{prefix}SENSOR-{sensor_name}.policy",
                        }
                    )
                    _render_template_to_file(
                        env,
                        "modsec/modsec_route.j2",
                        r["route_policy_file"],
                        r,
                    )

        if has_sensor:
            audit_root = f"{output_dir}/logs/audit"
            audit_dir = f"{audit_root}/{svc_name}"
            os.makedirs(audit_dir, exist_ok=True)
            for dpath in (audit_root, audit_dir):
                try:
                    os.chmod(dpath, 0o777)
                except OSError:
                    pass
            service["service_policy_file"] = (
                f"{output_dir}/modsec/conf/{prefix}SERVICE-{svc_name}.policy"
            )
            _render_template_to_file(
                env,
                "modsec/modsec_service.j2",
                service["service_policy_file"],
                service,
            )

        _render_template_to_file(env, "nginx/service.conf.j2", service_path, service)


def generate(data, output_dir=config.BASE_PATH, test=False):
    """Generates all Nginx configuration, sensor, and certificate files from Jinja2 templates."""
    t_dir = ["client_body", "fastcgi", "proxy", "scgi", "uwsgi", "ajp"]
    for t in t_dir:
        os.makedirs(f"{output_dir}/temp/{t}", exist_ok=True)
    access_dir = f"{output_dir}/logs/access"
    os.makedirs(access_dir, exist_ok=True)
    try:
        os.chmod(access_dir, 0o777)
    except OSError:
        pass

    _normalize_entities(data)
    data.update(
        {
            "IS_TEST": test,
            "config.BASE_PATH": config.BASE_PATH,
            "NGINX_WORKER_PROCESSES": config.NGINX_WORKER_PROCESSES,
        }
    )
    # Safe: Jinja2 is used exclusively to generate Nginx/ModSecurity server configuration files, not HTML.
    # nosemgrep: python.flask.security.xss.audit.direct-use-of-jinja2.direct-use-of-jinja2
    env = Environment(loader=FileSystemLoader("engine/templates"))

    conf_dir = (
        f"{output_dir}/nginx/conf/tests" if test else f"{output_dir}/nginx/conf/enabled"
    )
    os.makedirs(conf_dir, exist_ok=True)

    _render_template_to_file(
        env,
        "nginx/mime.types.j2",
        f"{conf_dir}/mime.types",
        data,
    )
    _render_template_to_file(
        env,
        "nginx/uwsgi_params.j2",
        f"{conf_dir}/uwsgi_params",
        data,
    )
    _render_template_to_file(
        env,
        "nginx/fastcgi_params.j2",
        f"{conf_dir}/fastcgi_params",
        data,
    )
    _render_template_to_file(
        env,
        "nginx/scgi_params.j2",
        f"{conf_dir}/scgi_params",
        data,
    )

    if "upstreams" in data:
        logger.info(f"[{output_dir}] - Generate {conf_dir}/upstreams.conf")
        _render_template_to_file(
            env,
            "nginx/upstreams.conf.j2",
            f"{conf_dir}/upstreams.conf",
            data,
        )
        prefix = "test-" if test else ""
        _extract_static_upstreams(output_dir, prefix, data["upstreams"])

    if "certificates" in data:
        prefix = "test-" if test else ""
        _generate_certificates(env, output_dir, prefix, data["certificates"])

    if "sensors" in data:
        conf = data.get("config") or {}
        ipxa = conf.get("ipxa") if isinstance(conf, dict) else {}
        if is_ipxa_enabled(ipxa):
            _generate_trusted_ips(f"{config.BASE_PATH}/modsec/coreruleset")
        _generate_sensors(env, output_dir, data, test)

    if "services" in data:
        _generate_services(env, output_dir, conf_dir, test, data)

    logger.info(f"[{output_dir}] - Generate {conf_dir}/fastcgi.conf")
    _render_template_to_file(
        env,
        "nginx/fastcgi.conf.j2",
        f"{conf_dir}/fastcgi.conf",
        data,
    )

    logger.info(f"[{output_dir}] - Generate {conf_dir}/nginx.conf")
    _render_template_to_file(env, "nginx/nginx.conf.j2", f"{conf_dir}/nginx.conf", data)
