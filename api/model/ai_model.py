from marshmallow import Schema, fields, validate


class TransactionAnalyzeRequestSchema(Schema):
    """Schema for validating AI transaction analysis requests."""

    transaction = fields.Dict(required=True)
    mode = fields.String(
        required=True,
        validate=validate.OneOf(["explain", "suggest_block", "suggest_allow"]),
    )
    lang = fields.String(load_default="en_US")


class RuleExplainRequestSchema(Schema):
    """Schema for validating AI security rule explanation requests."""

    rule = fields.Dict(required=True)
    lang = fields.String(load_default="en_US")


class AiModelsRequestSchema(Schema):
    """Schema for listing available models from an AI provider."""

    provider = fields.String(
        required=True,
        validate=validate.OneOf(["gemini", "groq", "openai"]),
    )
    api_key = fields.String(required=True)
