from datetime import datetime
from flask import Blueprint, request, Response
from marshmallow import ValidationError

from api.middleware.controllers.base_controller import (
    response_data,
    response_error_404,
    response_error_parse,
    response_ok,
    response_error,
    get_pagination,
    has_any_authority,
    response_data_removed,
)
from api.middleware.socket_manager import emit_event

from api.middleware.common_utils import deep_merge, replace_tz
from api.repository.certificate_repository import CertificateDao
from api.repository.config_repository import ChangeDao
from api.repository.service_repository import ServiceDao
from api.tools.ssl_tool import SSLTool
from config import TZ

routes = Blueprint("certificate", __name__)


def _compute_certificate_status(cert: dict, now_dt: datetime) -> str:
    if cert.get("force_renew"):
        return "EXPIRED"
    not_after = cert.get("not_after")
    if not_after and isinstance(not_after, datetime):
        return "EXPIRED" if replace_tz(not_after) < now_dt else "VALID"
    return "VALID"


@routes.after_request
def after(response: Response) -> Response:
    """
    Track changes after certificate modifications.
        response: The Flask response object
    Returns:
        Response: The modified response object
    """
    if request.method in [
        "PUT",
        "POST",
        "DELETE",
        "PATCH",
    ] and response.status_code in [200, 201]:
        with ChangeDao() as dao:
            if not dao.get_by_name("certificate"):
                dao.persist({"name": "certificate"})
            emit_event("tracking_evt")
    return response


@routes.route("/<certificate_id>", methods=["GET"])
@has_any_authority(authorities=["viewer", "superuser"])
def get(certificate_id: str) -> Response:
    """
    Retrieve a specific certificate by ID.

    Args:
        certificate_id: The unique identifier of the certificate

    Returns:
        Response: JSON response containing the certificate data or 404 error
    """
    with CertificateDao() as dao, ServiceDao() as dao_service:
        certificate = dao.get_by_id(certificate_id)
        if certificate:
            if SSLTool.ensure_extracted_info(certificate):
                dao.update_by_id(certificate_id, certificate)
            certificate["status"] = _compute_certificate_status(
                certificate, replace_tz(datetime.now())
            )
            certificate["in_use"] = dao_service.count_by_certificate_id(certificate_id)
            return response_data(certificate, schema=dao.schema)
        return response_error_404()


@routes.route("", methods=["GET"])
@has_any_authority(authorities=["viewer", "superuser"])
def search() -> Response:
    """
    Search and list all certificates with their current status.

    Returns:
        Response: JSON response containing paginated certificate list or 404 error
    """
    query = (
        request.args.get("query")
        or request.args.get("q")
        or request.args.get("name")
        or request.args.get("search")
    )
    status = request.args.get("status")
    in_use = request.args.get("in_use")
    with CertificateDao() as dao, ServiceDao() as dao_service:
        result = dao.search(
            query=query,
            pagination=get_pagination(),
            status=status,
            in_use=in_use,
        )

        if result and result["metadata"]["total_elements"] > 0:
            counts = dao_service.count_by_certificate_ids()
            renew_date = replace_tz(datetime.now())
            for cert in result["data"]:
                if SSLTool.ensure_extracted_info(cert) and cert.get("_id") is not None:
                    dao.update_by_id(cert["_id"], cert)
                cert["status"] = _compute_certificate_status(cert, renew_date)
                cert_id = cert.get("_id")
                cert["in_use"] = (
                    counts.get(cert_id, counts.get(str(cert_id), 0))
                    if cert_id is not None
                    else 0
                )
            return response_data(result, schema=dao.pageSchema)
        return response_error_404()


@routes.route("", methods=["POST"])
@has_any_authority(authorities=["superuser"])
def save() -> Response:
    """
    Create a new certificate.
    Supports three types of certificates:
    - EXTERNAL: Import existing certificate
    - MANAGED: Create managed certificate
    - SELF: Create self-signed certificate

    Returns:
        Response: JSON response containing the created certificate or error message
    """
    try:
        with CertificateDao() as dao:
            dto = dao.json_load(request.json)
            pk = None

            # Handle EXTERNAL certificate
            if "EXTERNAL" in dto["provider"]:
                crt = SSLTool.crt_from_pem(dto["certificate"])
                dto.update(SSLTool.extract_info_from_crt(crt))
                dto.update(
                    {
                        "status": (
                            "EXPIRED"
                            if replace_tz(dto["not_after"]) < datetime.now(TZ)
                            else "VALID"
                        ),
                        "force_renew": False,
                    }
                )
                pk = dao.persist(dto)

            # Handle MANAGED or SELF certificates
            elif dto["provider"] in ["MANAGED", "SELF"]:
                self_crt = SSLTool.create_certificate("localhost")
                self_chain = [SSLTool.crt_to_pem(c) for c in self_crt["chain"]]
                crt = {
                    "name": dto["name"],
                    "chain": "\n".join(self_chain),
                    "certificate": SSLTool.crt_to_pem(self_crt["certificate"]),
                    "private_key": SSLTool.private_to_pem(self_crt["private_key"]),
                    "subjects": self_crt["subjects"],
                    "not_before": self_crt["not_before"],
                    "not_after": self_crt["not_after"],
                    "force_renew": True,
                    "provider": dto["provider"],
                    "metadata": self_crt.get("metadata"),
                }
                pk = dao.persist(crt)

            certificate = dao.get_by_id(pk)
            return response_data(certificate, schema=dao.schema)
    except ValidationError as err:
        return response_error_parse(err)


@routes.route("/<certificate_id>", methods=["PUT"])
@has_any_authority(authorities=["superuser"])
def update(certificate_id: str) -> Response:
    """
    Update an existing certificate.

    Args:
        certificate_id: The unique identifier of the certificate to update

    Returns:
        Response: JSON response containing the updated certificate or error message
    """
    try:
        with CertificateDao() as dao:
            dto = dao.json_load(request.json)

            # Handle EXTERNAL certificate update
            if dto["provider"] in ["EXTERNAL"]:
                crt = SSLTool.crt_from_pem(dto["certificate"])
                dto.update(SSLTool.extract_info_from_crt(crt))
                dto.update(
                    {
                        "status": (
                            "EXPIRED"
                            if replace_tz(dto["not_after"]) < datetime.now(TZ)
                            else "VALID"
                        ),
                        "force_renew": True,
                    }
                )
                dao.update_by_id(certificate_id, dto)

            # Handle MANAGED or SELF certificate update
            elif dto["provider"] in ["MANAGED", "SELF"]:
                self_crt = SSLTool.create_certificate("localhost")
                self_chain = [SSLTool.crt_to_pem(c) for c in self_crt["chain"]]
                crt = {
                    "name": dto["name"],
                    "chain": "\n".join(self_chain),
                    "certificate": SSLTool.crt_to_pem(self_crt["certificate"]),
                    "private_key": SSLTool.private_to_pem(self_crt["private_key"]),
                    "subjects": self_crt["subjects"],
                    "not_before": self_crt["not_before"],
                    "not_after": self_crt["not_after"],
                    "force_renew": True,
                    "provider": dto["provider"],
                    "metadata": self_crt.get("metadata"),
                }
                dao.update_by_id(certificate_id, crt)

            return response_data(dto, schema=dao.schema)
    except ValidationError as err:
        return response_error_parse(err)


@routes.route("/<certificate_id>", methods=["PATCH"])
@has_any_authority(authorities=["superuser"])
def partial_update(certificate_id: str) -> Response:
    """
    Partially update a certificate with specific fields.

    Args:
        certificate_id: The unique identifier of the certificate to update

    Returns:
        Response: Success message or error response
    """
    try:
        with CertificateDao() as dao:
            c_new = dao.json_load(request.json, partial=True)
            c_new.pop("in_use", None)
            c_old = dao.get_by_id(certificate_id)
            dao.update_by_id(certificate_id, deep_merge(c_old, c_new))
            return response_ok("Certificate partially updated")
    except ValidationError as err:
        return response_error_parse(err)
    except Exception as err:
        return response_error(msg=str(err))


@routes.route("/<certificate_id>", methods=["DELETE"])
@has_any_authority(authorities=["superuser"])
def delete(certificate_id: str) -> Response:
    """
    Delete a certificate if it's not in use by any service.

    Args:
        certificate_id: The unique identifier of the certificate to delete

    Returns:
        Response: Success message or error response
    """
    with CertificateDao() as dao, ServiceDao() as dao_service:
        # Check if certificate is in use by any HTTPS service
        service_list = dao_service.get_all()
        if service_list and "data" in service_list and service_list["data"]:
            for service in service_list["data"]:
                cert = service.get("certificate")
                cert_id = cert.get("_id") if isinstance(cert, dict) else cert
                if cert and str(cert_id) == str(certificate_id):
                    service_name = service.get("name", "Unknown")
                    service_id = service.get("_id")
                    return response_error(
                        f"Certificate in use by service: {service_name} (ID: {service_id})",
                        code=406,
                        details={"service_id": service_id, "service_name": service_name},
                    )
        result = dao.delete_by_id(certificate_id)
        return response_data_removed(certificate_id) if result else response_error_404()
