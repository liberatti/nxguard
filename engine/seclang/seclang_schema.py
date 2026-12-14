from marshmallow import EXCLUDE, Schema, fields, validate


class DataObjectSchema(Schema):
    """
    Schema for data object validation and serialization.

    This schema defines the structure and validation rules for data objects.
    """

    class Meta:
        unknown = EXCLUDE

    _id = fields.String()
    name = fields.String()
    content = fields.List(fields.String())


class SecBaseSchema(Schema):
    """
    Base schema for security language validation and serialization.

    This schema defines the common structure and validation rules
    for security language documents.
    """

    class Meta:
        unknown = EXCLUDE

    _id = fields.String(allow_none=True)
    schema_type = fields.String(
        load_default="SecRule", dump_default="SecRule", allow_none=True
    )
    code = fields.Integer(allow_none=True)
    seq = fields.Integer(allow_none=True)
    phase = fields.Integer(allow_none=True)
    action = fields.String(allow_none=True)
    logging = fields.String(allow_none=True)
    audit_log = fields.String(allow_none=True)
    version = fields.String(allow_none=True)
    raw = fields.String(allow_none=True)
    msg = fields.String(allow_none=True)

    @classmethod
    def schema_class(cls, schema_type: str) -> type:
        """
        Returns the appropriate schema class based on the schema type.

        Args:
            schema_type (str): Type of schema to return

        Returns:
            type: Schema class

        Raises:
            ValueError: If the schema type is unknown
        """
        schema_classes = {
            "SecAction": SecAction,
            "SecMarker": SecMarker,
            "SecRule": SecRule,
            "SecComponentSignature": SecComponentSignature,
        }

        if schema_type in schema_classes:
            return schema_classes[schema_type]
        else:
            raise ValueError(f"Unknown type: {schema_type}")


class SecAction(SecBaseSchema):
    """
    Schema for security action validation and serialization.

    This schema defines the structure and validation rules for security actions.
    """

    class Meta:
        unknown = EXCLUDE

    schema_type = fields.String(
        load_default="SecAction", dump_default="SecAction", allow_none=True
    )
    initcol = fields.List(fields.String())
    t = fields.List(fields.String())
    setvar = fields.List(fields.String())
    tag = fields.String()
    ctl = fields.List(fields.String(), allow_none=True)


class SecComponentSignature(SecBaseSchema):
    """
    Schema for component signature validation and serialization.

    This schema defines the structure and validation rules for component signatures.
    """

    class Meta:
        unknown = EXCLUDE

    schema_type = fields.String(
        load_default="SecComponentSignature", dump_default="SecComponentSignature", allow_none=True
    )
    text = fields.String(allow_none=True)


class SecMarker(SecBaseSchema):
    """
    Schema for security marker validation and serialization.

    This schema defines the structure and validation rules for security markers.
    """

    class Meta:
        unknown = EXCLUDE

    schema_type = fields.String(
        load_default="SecMarker", dump_default="SecMarker", allow_none=True
    )
    text = fields.String(allow_none=True)


class SecRule(SecBaseSchema):
    """
    Schema for security rule validation and serialization.

    This schema defines the structure and validation rules for security rules.
    """

    class Meta:
        unknown = EXCLUDE

    msg = fields.String(allow_none=True)
    comment = fields.String(allow_none=True)
    logdata = fields.String(allow_none=True)
    severity = fields.String(allow_none=True)
    condition = fields.String(allow_none=True)
    scope = fields.List(fields.String(), allow_none=True)
    tags = fields.List(fields.String(), allow_none=True)
    attachment = fields.String(allow_none=True)
    chain_starter = fields.Boolean(
        allow_none=False, load_default=False, dump_default=False
    )


class RuleCategorySchema(Schema):
    """
    Schema for rule category validation and serialization.

    This schema defines the structure and validation rules for rule categories.
    """

    class Meta:
        unknown = EXCLUDE

    _id = fields.String(required=False, allow_none=True)
    name = fields.String(required=True)
    seq = fields.Integer(required=False, allow_none=True)
    phase = fields.Integer(
        required=True
    )  # 1-config, 2-request, 3-request-block, 4-response, 5-response-block, 6-correlation
    file = fields.String(required=False, allow_none=True)
    scope = fields.String(required=False, allow_none=True)
    rules = fields.Nested(SecRule, many=True, required=False, allow_none=True)
    exclusions = fields.List(fields.Integer(), allow_none=True)
    system = fields.Boolean(required=False)
    provider = fields.String(required=False, allow_none=True)
    srctype = fields.String(
        required=False,
        dump_default="feed",
        load_default="feed",
        validate=validate.OneOf(["feed", "user"]),
    )
