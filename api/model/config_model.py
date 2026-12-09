from marshmallow import EXCLUDE, Schema, fields, validate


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


class ConfigIpxaSchema(Schema):
    url = fields.String(allow_none=True)
    key = fields.String(allow_none=True)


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
    gemini = fields.Nested(ConfigAiSchema, allow_none=True)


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
