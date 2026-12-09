from flask import Blueprint, Response, request
from marshmallow import ValidationError

from api.middleware.controllers.base_controller import (
    has_any_authority,
    response_data,
    response_error,
    response_error_parse,
)
from api.model.ai_model import TransactionAnalyzeRequestSchema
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
        )
        return response_data(result)
    except AiConfigError as exc:
        return response_error(msg="AI_NOT_CONFIGURED", details=str(exc), code=503)
    except AiUpstreamError as exc:
        return response_error(msg="AI_UPSTREAM_ERROR", details=str(exc), code=502)
