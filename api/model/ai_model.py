from marshmallow import Schema, fields, validate


class TransactionAnalyzeRequestSchema(Schema):
    """Schema for validating AI transaction analysis requests."""

    transaction = fields.Dict(required=True)
    mode = fields.String(
        required=True,
        validate=validate.OneOf(["explain", "suggest_block", "suggest_allow"]),
    )
    lang = fields.String(load_default="en_US")
    custom_prompt = fields.String(
        allow_none=True,
        load_default=None,
        validate=validate.Length(max=2000),
    )
    previous_secrule = fields.String(
        allow_none=True,
        load_default=None,
        validate=validate.Length(max=4000),
    )


class RuleExplainRequestSchema(Schema):
    """Schema for validating AI security rule explanation requests."""

    rule = fields.Dict(required=True)
    lang = fields.String(load_default="en_US")


class ApplyErrorExplainRequestSchema(Schema):
    """Schema for validating AI configuration apply error explanation requests."""

    error = fields.String(required=True, validate=validate.Length(min=1, max=8000))
    lang = fields.String(load_default="en_US")


class RulesetAnalyzeRequestSchema(Schema):
    """Schema for validating AI ruleset analysis requests."""

    category = fields.Dict(required=True)
    lang = fields.String(load_default="en_US")
    custom_prompt = fields.String(
        allow_none=True,
        load_default=None,
        validate=validate.Length(max=2000),
    )
    previous_secrule = fields.String(
        allow_none=True,
        load_default=None,
        validate=validate.Length(max=4000),
    )


class AiModelsRequestSchema(Schema):
    """Schema for listing available models from an AI provider."""

    provider = fields.String(
        required=True,
        validate=validate.OneOf(["gemini", "groq", "openai"]),
    )
    api_key = fields.String(required=True)
