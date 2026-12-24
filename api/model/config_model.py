from marshmallow import EXCLUDE, Schema, fields, post_dump, post_load, validate


class ConfigArchiveSchema(Schema):
    enabled = fields.Boolean()
    archive_after = fields.Integer()  # minutes
    purge_after = fields.Integer()  # days
    type = fields.String()  # elasticsearch, syslog
    url = fields.String()
    username = fields.String()
    password = fields.String()


class ConfigLoggingSchema(Schema):
    mode = fields.String()  # local, elasticsearch
    type = fields.String(allow_none=True)
    audit_log_parts = fields.String(allow_none=True, load_default="ABHF")
    index_url = fields.String(allow_none=True)
    index_username = fields.String(allow_none=True)
    index_password = fields.String(allow_none=True)
    dashboard_url = fields.String(allow_none=True)
    dashboard_username = fields.String(allow_none=True)
    dashboard_password = fields.String(allow_none=True)


class ConfigPurgeSchema(Schema):
    enabled = fields.Boolean()
    purge_after = fields.Integer()  # days


def is_ipxa_enabled(ipxa_conf) -> bool:
    """Return True when IPXA has URL and key configured and is not explicitly disabled."""
    if not isinstance(ipxa_conf, dict):
        return False
    url = (ipxa_conf.get("url") or "").strip()
    key = (ipxa_conf.get("key") or "").strip()
    if not url or not key:
        return False
    if "enabled" in ipxa_conf and ipxa_conf["enabled"] is not None:
        return bool(ipxa_conf["enabled"])
    return True


class ConfigIpxaSchema(Schema):
    enabled = fields.Boolean(allow_none=True)
    url = fields.String(allow_none=True)
    key = fields.String(allow_none=True)

    @post_load
    @post_dump
    def normalize_enabled(self, data, **kwargs):
        url = (data.get("url") or "").strip()
        key = (data.get("key") or "").strip()
        if not url or not key:
            data["enabled"] = False
        elif data.get("enabled") is None:
            data["enabled"] = True
        return data


class ConfigAuditSettingsSchema(Schema):
    retain_versions = fields.Integer(load_default=50, dump_default=50)


class ConfigAiSchema(Schema):
    provider = fields.String(
        allow_none=True,
        load_default="gemini",
        validate=validate.OneOf(["gemini", "groq", "openai"]),
    )
    api_key = fields.String(allow_none=True)
    model = fields.String(allow_none=True)


class ConfigSchema(Schema):
    class Meta:
        unknown = EXCLUDE

    _id = fields.Integer()
    cluster_id = fields.String()
    ca_certificate = fields.String(allow_none=True)
    ca_private = fields.String(allow_none=True)
    acme_directory_url = fields.String(allow_none=True)
    dns_resolver = fields.String(allow_none=True)
    active_scn = fields.String(allow_none=True)
    archive = fields.Nested(ConfigArchiveSchema, allow_none=True)
    logging = fields.Nested(ConfigLoggingSchema, allow_none=True)
    purge = fields.Nested(ConfigPurgeSchema, allow_none=True)
    ipxa = fields.Nested(ConfigIpxaSchema, allow_none=True)
    audit = fields.Nested(ConfigAuditSettingsSchema, allow_none=True)
    ai = fields.Nested(ConfigAiSchema, allow_none=True)
    integrations = fields.Method("get_integrations", dump_only=True)

    @staticmethod
    def get_integrations(obj) -> dict:
        if not isinstance(obj, dict):
            return {
                "logging_mode": "local",
                "elasticsearch": False,
                "dashboards": False,
                "ipxa": False,
                "ai": False,
            }
        logging_conf = obj.get("logging") or {}
        logging_mode = logging_conf.get("mode") or "local"
        is_es_mode = logging_mode == "elasticsearch"
        index_url = (logging_conf.get("index_url") or logging_conf.get("url") or "").strip()
        dash_url = (logging_conf.get("dashboard_url") or "").strip()
        ai_conf = obj.get("ai") or {}
        return {
            "logging_mode": logging_mode,
            "elasticsearch": bool(is_es_mode and index_url),
            "dashboards": bool(is_es_mode and dash_url),
            "ipxa": is_ipxa_enabled(obj.get("ipxa")),
            "ai": bool((ai_conf.get("api_key") or "").strip()),
        }


class ConfigBackupSchema(Schema):
    class Meta:
        unknown = EXCLUDE

    _id = fields.Integer()
    scn = fields.String()
    created_at = fields.DateTime()
    data = fields.Raw()


class ChangeSchema(Schema):
    class Meta:
        unknown = EXCLUDE

    _id = fields.Integer()
    name = fields.String()
