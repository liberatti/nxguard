from flask import Blueprint, Response, request
from marshmallow import ValidationError

from api.middleware.controllers.base_controller import (
    get_pagination,
    has_any_authority,
    response_data,
    response_data_removed,
    response_error,
    response_error_404,
    response_error_parse,
)
from api.middleware.socket_manager import emit_event
from api.model.tls_profile_model import get_tls_catalog
from api.repository.config_repository import ChangeDao
from api.repository.service_repository import ServiceDao
from api.repository.tls_profile_repository import TlsProfileDao

routes = Blueprint("tls_profile", __name__)


@routes.after_request
def after(response: Response) -> Response:
    """Track changes after TLS profile modifications."""
    if request.method in [
        "PUT",
        "POST",
        "DELETE",
        "PATCH",
    ] and response.status_code in [200, 201]:
        with ChangeDao() as dao:
            if not dao.get_by_name("tls_profile"):
                dao.persist({"name": "tls_profile"})
            emit_event("tracking_evt")
    return response


@routes.route("/catalog", methods=["GET"])
@has_any_authority(authorities=["viewer", "superuser"])
def catalog() -> Response:
    """Return the supported TLS protocols, ciphers, curves, and timeouts catalog."""
    return response_data(get_tls_catalog())


@routes.route("", methods=["GET"])
@has_any_authority(authorities=["viewer", "superuser"])
def search() -> Response:
    """Search and list TLS profiles with usage counts."""
    query = (
        request.args.get("query")
        or request.args.get("q")
        or request.args.get("name")
        or request.args.get("search")
    )
    security_level = request.args.get("security_level")
    builtin = request.args.get("builtin")
    in_use = request.args.get("in_use")

    with TlsProfileDao() as dao, ServiceDao() as service_dao:
        result = dao.search(
            query=query,
            pagination=get_pagination(),
            security_level=security_level,
            builtin=builtin,
            in_use=in_use,
        )
        if result and result["metadata"]["total_elements"] > 0:
            counts = service_dao.count_by_tls_profile_ids()
            for profile in result["data"]:
                pid = profile.get("_id")
                profile["in_use"] = (
                    counts.get(pid, counts.get(str(pid), 0))
                    if pid is not None
                    else 0
                )
            return response_data(result, schema=dao.pageSchema)
        return response_error_404()


@routes.route("/<profile_id>", methods=["GET"])
@has_any_authority(authorities=["viewer", "superuser"])
def get(profile_id: str) -> Response:
    """Retrieve a specific TLS profile by ID."""
    with TlsProfileDao() as dao, ServiceDao() as service_dao:
        profile = dao.get_by_id(profile_id)
        if not profile:
            return response_error_404()
        profile["in_use"] = service_dao.count_by_tls_profile_id(profile_id)
        return response_data(profile, schema=dao.schema)


@routes.route("", methods=["POST"])
@has_any_authority(authorities=["superuser"])
def save() -> Response:
    """Create a custom TLS profile."""
    try:
        with TlsProfileDao() as dao:
            dto = dao.json_load(request.json)
            existing = dao.get_by_name(dto["name"])
            if existing:
                return response_error(
                    f"TLS profile name already exists: {dto['name']}", code=406
                )
            dto["builtin"] = False
            dto["is_default"] = False
            pk = dao.persist(dto)
            created = dao.get_by_id(pk)
            if created:
                created["in_use"] = 0
            return response_data(created, schema=dao.schema)
    except ValidationError as err:
        return response_error_parse(err)


@routes.route("/<profile_id>", methods=["PUT"])
@has_any_authority(authorities=["superuser"])
def update(profile_id: str) -> Response:
    """Update an existing custom TLS profile."""
    try:
        with TlsProfileDao() as dao, ServiceDao() as service_dao:
            existing = dao.get_by_id(profile_id)
            if not existing:
                return response_error_404()
            if existing.get("builtin"):
                return response_error(
                    "Built-in TLS profiles cannot be modified", code=406
                )

            dto = dao.json_load(request.json)
            duplicate = dao.get_by_name(dto["name"])
            if duplicate and str(duplicate.get("_id")) != str(profile_id):
                return response_error(
                    f"TLS profile name already exists: {dto['name']}", code=406
                )

            dto["builtin"] = False
            dto["is_default"] = False
            dao.update_by_id(profile_id, dto)
            updated = dao.get_by_id(profile_id)
            if updated:
                updated["in_use"] = service_dao.count_by_tls_profile_id(profile_id)
            return response_data(updated, schema=dao.schema)
    except ValidationError as err:
        return response_error_parse(err)


@routes.route("/<profile_id>", methods=["DELETE"])
@has_any_authority(authorities=["superuser"])
def delete(profile_id: str) -> Response:
    """Delete a custom TLS profile if not in use by any service."""
    with TlsProfileDao() as dao, ServiceDao() as service_dao:
        existing = dao.get_by_id(profile_id)
        if not existing:
            return response_error_404()
        if existing.get("builtin"):
            return response_error(
                "Built-in TLS profiles cannot be deleted", code=406
            )

        service_list = service_dao.get_all(dependents=False)
        if service_list and "data" in service_list and service_list["data"]:
            for service in service_list["data"]:
                tp = service.get("tls_profile")
                tp_id = tp.get("_id") if isinstance(tp, dict) else tp
                if tp and str(tp_id) == str(profile_id):
                    service_name = service.get("name", "Unknown")
                    service_id = service.get("_id")
                    return response_error(
                        f"TLS profile in use by service: {service_name} (ID: {service_id})",
                        code=406,
                        details={
                            "service_id": service_id,
                            "service_name": service_name,
                        },
                    )

        result = dao.delete_by_id(profile_id)
        return response_data_removed(profile_id) if result else response_error_404()
