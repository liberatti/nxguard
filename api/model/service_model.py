from marshmallow import EXCLUDE, Schema, ValidationError, fields, post_load, validates_schema

from api.model.certificate_model import CertificateSchema
from api.model.route_model import RouteSchema
from api.model.tls_profile_model import TlsProfileRefSchema


class HeaderSchema(Schema):
    class Meta:
        unknown = EXCLUDE

    name = fields.String()
    content = fields.String()
    direction = fields.String(
        allow_none=True, load_default="RESPONSE", dump_default="RESPONSE"
    )

    @post_load
    def normalize_direction(self, data, **kwargs):
        direction = str(data.get("direction") or "RESPONSE").strip().upper()
        data["direction"] = "REQUEST" if direction == "REQUEST" else "RESPONSE"
        return data


class BindSchema(Schema):
    class Meta:
        unknown = EXCLUDE

    port = fields.Integer()
    protocol = fields.String()
    ssl_upgrade = fields.Boolean(
        allow_none=True, load_default=False, dump_default=False
    )
    ssl_upgrade_port = fields.Integer(
        allow_none=True, load_default=443, dump_default=443
    )

    @post_load
    def make_bind(self, data, **kwargs):
        if data.get("ssl_upgrade") is None:
            data["ssl_upgrade"] = False
        if data.get("ssl_upgrade_port") is None:
            data["ssl_upgrade_port"] = 443
        return data


class ServiceSchema(Schema):
    class Meta:
        unknown = EXCLUDE

    _id = fields.Integer()
    name = fields.String()
    body_limit = fields.Integer()
    timeout = fields.Integer()
    active = fields.Boolean()
    buffer = fields.Integer()
    bindings = fields.Nested(BindSchema, many=True)
    headers = fields.Nested(HeaderSchema, many=True)
    routes = fields.Nested(RouteSchema, many=True, allow_none=True)
    compression_types = fields.List(fields.String())
    rate_limit_per_sec = fields.Integer()
    sans = fields.List(fields.String())
    ssl_protocols = fields.List(
        fields.String(), allow_none=True, load_default=list
    )
    tls_profile = fields.Nested(TlsProfileRefSchema, allow_none=True)
    certificate = fields.Nested(CertificateSchema, allow_none=True)
    ssl_client_ca = fields.String()
    ssl_client_auth = fields.Boolean()

    @post_load
    def clear_ssl_without_https_binding(self, data, **kwargs):
        if "bindings" in data:
            bindings = data.get("bindings") or []
            has_https = any(
                str(b.get("protocol") or "").strip().upper() == "HTTPS"
                for b in bindings
                if isinstance(b, dict)
            )
            if not has_https:
                data["certificate"] = None
                data["tls_profile"] = None
        return data

    @validates_schema
    def validate_ssl_certificate(self, data, **kwargs):
        if "bindings" not in data:
            return
        bindings = data.get("bindings") or []
        has_https = any(
            str(b.get("protocol") or "").strip().upper() == "HTTPS"
            for b in bindings
            if isinstance(b, dict)
        )
        if has_https:
            cert = data.get("certificate")
            has_cert = isinstance(cert, dict) and bool(cert.get("_id") or cert.get("name"))
            if not has_cert:
                raise ValidationError(
                    "Certificate is required when an HTTPS binding is configured.",
                    "certificate",
                )
