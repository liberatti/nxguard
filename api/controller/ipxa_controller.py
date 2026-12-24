from flask import Blueprint, Response, request
from marshmallow import ValidationError

from api.middleware.controllers.base_controller import (
    response_data,
    response_error,
    response_error_404,
    response_error_parse,
    has_any_authority,
)
from api.model.ipxa_model import IpxaTestRequestSchema
from api.services.feed_service import (
    FeedService,
    IpxaAuthError,
    IpxaConfigError,
    IpxaUpstreamError,
)

routes = Blueprint("ipxa", __name__)


@routes.route("/stats", methods=["GET"])
@has_any_authority(authorities=["viewer", "superuser"])
def stats() -> Response:
    """
    Retrieve IPXA statistics.

    Returns:
        Response: JSON response containing IPXA stats or 404 error
    """
    with FeedService() as feed_service:
        data = feed_service.get_stats()
        return (
            response_data(data)
            if data and isinstance(data, dict)
            else response_error_404()
        )


@routes.route("/test", methods=["POST"])
@has_any_authority(authorities=["superuser"])
def test_connection() -> Response:
    """
    Test connectivity and API key authentication against an IPXA service.

    Returns:
        Response: JSON response indicating connectivity or error status
    """
    schema = IpxaTestRequestSchema()
    try:
        payload = schema.load(request.json or {})
    except ValidationError as err:
        return response_error_parse(err)

    try:
        result = FeedService.test_connection(
            payload["url"], payload.get("key") or ""
        )
        return response_data(result)
    except IpxaConfigError:
        return response_error(msg="IPXA_INVALID_URL", code=400)
    except IpxaAuthError:
        return response_error(msg="IPXA_AUTH_ERROR", code=502)
    except IpxaUpstreamError:
        return response_error(msg="IPXA_CONNECTION_ERROR", code=502)
