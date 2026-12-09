from marshmallow import Schema, fields, validate


class TransactionAnalyzeRequestSchema(Schema):
    """Schema for validating AI transaction analysis requests."""

    transaction = fields.Dict(required=True)
    mode = fields.String(
        required=True,
        validate=validate.OneOf(["explain", "suggest_block", "suggest_allow"]),
    )
    lang = fields.String(load_default="en_US")
