from flask import Blueprint, Response, request
from marshmallow import ValidationError

from api.middleware.controllers.base_controller import (
    has_any_authority,
    response_data,
    response_error,
    response_error_parse,
)
from api.model.ai_model import (
    AiModelsRequestSchema,
    ApplyErrorExplainRequestSchema,
    RuleExplainRequestSchema,
    RulesetAnalyzeRequestSchema,
    TransactionAnalyzeRequestSchema,
)
from api.services.ai_service import (
    AiConfigError,
    AiService,
    AiUpstreamError,
)

routes = Blueprint("ai", __name__)


@routes.route("/analyze", methods=["POST"])
@has_any_authority(authorities=["viewer", "superuser"])
def analyze_transaction() -> Response:
    """Analyze a Threat Detection transaction raw JSON using Gemini."""
    schema = TransactionAnalyzeRequestSchema()
    try:
        payload = schema.load(request.json or {})
    except ValidationError as err:
        return response_error_parse(err)

    service = AiService()
    try:
        result = service.analyze_transaction(
            transaction=payload["transaction"],
            mode=payload["mode"],
            lang=payload.get("lang", "en_US"),
            custom_prompt=payload.get("custom_prompt"),
            previous_secrule=payload.get("previous_secrule"),
        )
        return response_data(result)
    except AiConfigError as exc:
        return response_error(msg="AI_NOT_CONFIGURED", details=str(exc), code=503)
    except AiUpstreamError as exc:
        return response_error(msg="AI_UPSTREAM_ERROR", details=str(exc), code=502)
    except Exception as exc:
        return response_error(msg="AI_ANALYZE_ERROR", details=str(exc), code=500)


@routes.route("/explain-rule", methods=["POST"])
@has_any_authority(authorities=["viewer", "superuser"])
def explain_rule() -> Response:
    """Explain a ModSecurity / SecLang security rule using the configured AI provider."""
    schema = RuleExplainRequestSchema()
    try:
        payload = schema.load(request.json or {})
    except ValidationError as err:
        return response_error_parse(err)

    service = AiService()
    try:
        result = service.explain_rule(
            rule=payload["rule"],
            lang=payload.get("lang", "en_US"),
        )
        return response_data(result)
    except AiConfigError as exc:
        return response_error(msg="AI_NOT_CONFIGURED", details=str(exc), code=503)
    except AiUpstreamError as exc:
        return response_error(msg="AI_UPSTREAM_ERROR", details=str(exc), code=502)
    except Exception as exc:
        return response_error(msg="AI_ANALYZE_ERROR", details=str(exc), code=500)


@routes.route("/explain-apply-error", methods=["POST"])
@has_any_authority(authorities=["viewer", "superuser"])
def explain_apply_error() -> Response:
    """Explain a NGINX/ModSecurity configuration apply error using AI."""
    schema = ApplyErrorExplainRequestSchema()
    try:
        payload = schema.load(request.json or {})
    except ValidationError as err:
        return response_error_parse(err)

    service = AiService()
    try:
        result = service.explain_apply_error(
            error_text=payload["error"],
            lang=payload.get("lang", "en_US"),
        )
        return response_data(result)
    except AiConfigError as exc:
        return response_error(msg="AI_NOT_CONFIGURED", details=str(exc), code=503)
    except AiUpstreamError as exc:
        return response_error(msg="AI_UPSTREAM_ERROR", details=str(exc), code=502)


@routes.route("/analyze-ruleset", methods=["POST"])
@has_any_authority(authorities=["viewer", "superuser"])
def analyze_ruleset() -> Response:
    """Analyze a RuleCategory ruleset and propose SecLang improvements."""
    schema = RulesetAnalyzeRequestSchema()
    try:
        payload = schema.load(request.json or {})
    except ValidationError as err:
        return response_error_parse(err)

    service = AiService()
    try:
        result = service.analyze_ruleset(
            category=payload["category"],
            lang=payload.get("lang", "en_US"),
            custom_prompt=payload.get("custom_prompt"),
        )
        return response_data(result)
    except AiConfigError as exc:
        return response_error(msg="AI_NOT_CONFIGURED", details=str(exc), code=503)
    except AiUpstreamError as exc:
        return response_error(msg="AI_UPSTREAM_ERROR", details=str(exc), code=502)
    except Exception as exc:
        return response_error(msg="AI_ANALYZE_ERROR", details=str(exc), code=500)


@routes.route("/models", methods=["POST"])
@has_any_authority(authorities=["superuser"])
def list_models() -> Response:
    """Validate AI provider credentials and return available models."""
    schema = AiModelsRequestSchema()
    try:
        payload = schema.load(request.json or {})
    except ValidationError as err:
        return response_error_parse(err)

    service = AiService(provider=payload["provider"], api_key=payload["api_key"])
    try:
        models = service.list_models()
        return response_data({"provider": service.provider, "models": models})
    except AiConfigError as exc:
        return response_error(msg="AI_NOT_CONFIGURED", details=str(exc), code=400)
    except AiUpstreamError as exc:
        return response_error(msg="AI_UPSTREAM_ERROR", details=str(exc), code=502)
