import json
from api.services.feed_service import FeedService
from flask import Blueprint, Response, request
from marshmallow import ValidationError
from api.middleware.controllers.base_controller import (
    response_data,
    response_error,
    response_error_404,
    response_error_parse,
    has_any_authority,
)
from api.middleware.socket_manager import emit_event
from api.middleware.logging_manager import logger

import engine.admin as c_admin
import engine.build as c_builder
from api.model.config_model import ConfigSchema
from api.repository.config_repository import ChangeDao, ConfigDao
from api.repository.upstream_repository import NodeStatusDao
from api.services.config_audit_service import ConfigAuditService
from api.services.system_overview_service import SystemOverviewService
from api.tasks import renew_certificates
from api.tools.ssl_tool import SSLTool
from engine.elasticsearch.elasticsearch_setup import ElasticsearchSetupService

routes = Blueprint("config", __name__)


_NON_MUTATING_CONFIG_SUFFIXES = (
    "/apply",
    "/nodes/heartbeat",
    "/elasticsearch/connect",
    "/dashboards/import",
    "/history/prune",
)


@routes.after_request
def after(response: Response) -> Response:
    if (
        request.method
        in [
            "PUT",
            "POST",
            "DELETE",
            "PATCH",
        ]
        and response.status_code in [200, 201]
        and not request.path.endswith(_NON_MUTATING_CONFIG_SUFFIXES)
    ):
        with ChangeDao() as dao:
            if not dao.get_by_name("config"):
                dao.persist({"name": "config"})
            emit_event("tracking_evt")
    return response


@routes.route("/health", methods=["GET"])
def health() -> Response:
    with NodeStatusDao() as node_dao:
        nodes = node_dao.get_active_nodes()
    with ChangeDao() as change_dao:
        changes = change_dao.get_all()
        changes_list = (
            [c["name"] for c in changes["data"]]
            if changes and "data" in changes
            else []
        )
    return response_data(
        {
            "nodes": nodes,
            "apply_pendding": changes_list,
            "changes": changes["data"] if changes and "data" in changes else [],
        }
    )


@routes.route("/changes", methods=["GET"])
@has_any_authority(authorities=["viewer", "superuser"])
def get_changes() -> Response:
    with ChangeDao() as change_dao:
        changes = change_dao.get_all()
        return response_data(changes, change_dao.pageSchema)


@routes.route("/apply", methods=["GET", "POST"])
@has_any_authority(authorities=["superuser"])
def apply_config() -> Response:
    conf = c_builder.get_config()
    val = c_admin.validate(conf)
    if val and val.get("status") == "ok":
        cst = c_admin.apply(val["scn"])
        if cst and cst.get("status") == "ok":
            applied_scn = cst.get("scn")
            with ChangeDao() as change_dao:
                if change_dao.has_certificate_change():
                    renewed_scn = renew_certificates()
                    if renewed_scn:
                        applied_scn = renewed_scn

                change_dao.delete_all()

            emit_event("tracking_aply")
            return response_data({"status": "ok", "scn": applied_scn})
        else:
            return response_error(
                f"Failed to apply config: {cst.get('message') if cst else 'Unknown error'}"
            )
    else:
        return response_error(
            f"Failed to validate config: {val.get('message') if val else 'Unknown error'}"
        )


@routes.route("", methods=["GET"])
@has_any_authority(authorities=["superuser"], _internal=True)
def config() -> Response:
    with ConfigDao() as dao:
        return response_data(dao.get_active(), dao.schema)


@routes.route("/scn", methods=["GET"])
@has_any_authority(authorities=["superuser"], _internal=True)
def cluster_scn() -> Response:
    with ConfigDao() as dao:
        active_scn = dao.get_active_scn()
    return response_data({"scn": active_scn})


@routes.route("/cluster", methods=["GET"])
@has_any_authority(authorities=["superuser"], _internal=True)
def cluster_config() -> Response:
    conf = c_builder.get_last_applied_config() or c_builder.get_config() or {}
    if isinstance(conf, dict) and not conf.get("scn"):
        with ConfigDao() as dao:
            active_scn = dao.get_active_scn()
        conf = dict(conf)
        conf["scn"] = active_scn or (conf.get("config") or {}).get("active_scn")
    return Response(
        json.dumps(conf, default=str),
        mimetype="application/json",
    )


@routes.route("/ca/regenerate", methods=["POST"])
@has_any_authority(authorities=["superuser"])
def regenerate_ca() -> Response:
    try:
        ca_dict = SSLTool.gen_ca(crt_cn="nxguard-CA")
        ca_payload = {
            "ca_certificate": SSLTool.crt_to_pem(ca_dict["certificate"]),
            "ca_private": SSLTool.private_to_pem(ca_dict["private_key"]),
        }
        with ConfigDao() as dao:
            active = dao.get_active()
            if not active:
                return response_error_404()
            dao.update_by_id(active["_id"], ca_payload)
            return response_data(dao.get_active(), dao.schema)
    except Exception as ex:
        logger.error(f"Failed to regenerate internal CA: {ex}")
        return response_error(f"Failed to regenerate internal CA: {str(ex)}")


@routes.route("", methods=["PUT"])
@routes.route("/<_id>", methods=["PUT"])
@has_any_authority(authorities=["superuser"])
def update(_id=None) -> Response:
    try:
        with ConfigDao() as dao:
            active = dao.get_active()
            conf_id = _id or (active["_id"] if active else 1)
            config_dict = dao.json_load(request.json)
            dao.update_by_id(conf_id, config_dict)
            return response_data(dao.get_active(), dao.schema)
    except ValidationError as err:
        return response_error_parse(err)


@routes.route("/backup", methods=["POST"])
@has_any_authority(authorities=["superuser"])
def backup_import() -> Response:
    try:
        if "file" in request.files:
            uploaded_file = request.files["file"]
            content = uploaded_file.read().decode("utf-8")
            data = json.loads(content)
        elif "jsonfile" in request.files:
            uploaded_file = request.files["jsonfile"]
            content = uploaded_file.read().decode("utf-8")
            data = json.loads(content)
        elif "zipfile" in request.files:
            uploaded_file = request.files["zipfile"]
            content = uploaded_file.read().decode("utf-8")
            data = json.loads(content)
        elif request.is_json:
            data = request.get_json()
        else:
            return response_error("No JSON configuration file provided")

        c_builder.init_from_data(data=data)
        with ChangeDao() as dao:
            if not dao.get_by_name("config"):
                dao.persist({"name": "config"})
            emit_event("tracking_evt")
        return response_data(
            {"status": "ok", "message": "Configuration imported successfully"}
        )
    except Exception as e:
        logger.error(f"Error importing configuration: {e}")
        return response_error(f"Failed to import configuration: {str(e)}")


@routes.route("/geo", methods=["GET"])
@has_any_authority(authorities=["viewer", "superuser"])
def get_geo_countries() -> Response:
    with FeedService() as feed_service:
        feed = feed_service.get_geo_countries()
        return response_data(feed) if feed else response_error_404()


@routes.route("/history", methods=["GET"])
@has_any_authority(authorities=["viewer", "superuser"])
def get_config_history() -> Response:
    page = request.args.get("page", 1, type=int)
    per_page = request.args.get("per_page", 20, type=int)
    with ConfigAuditService() as audit_service:
        history = audit_service.get_history(page=page, per_page=per_page)
        return response_data(history)


@routes.route("/history/<scn>/export-summary", methods=["GET"])
@has_any_authority(authorities=["viewer", "superuser"])
def get_config_export_summary(scn: str) -> Response:
    with ConfigAuditService() as audit_service:
        summary = audit_service.get_export_summary(scn=scn)
        if not summary:
            return response_error_404()
        return response_data(summary)


@routes.route("/history/<scn>/diff", methods=["GET"])
@has_any_authority(authorities=["viewer", "superuser"])
def get_config_diff(scn: str) -> Response:
    base_scn = request.args.get("base_scn")
    mode = request.args.get("mode")
    with ConfigAuditService() as audit_service:
        diff_data = audit_service.get_version_diff(scn=scn, base_scn=base_scn, mode=mode)
        if not diff_data:
            return response_error_404()
        return response_data(diff_data)


@routes.route("/history/<scn>/apply", methods=["POST"])
@has_any_authority(authorities=["superuser"])
def apply_history_version(scn: str) -> Response:
    try:
        with ConfigAuditService() as audit_service:
            result = audit_service.restore_version(scn=scn)
            return response_data(result)
    except ValueError as ve:
        return response_error(str(ve))
    except Exception as ex:
        logger.error(f"Failed to restore configuration version {scn}: {ex}")
        return response_error(f"Failed to apply configuration version: {str(ex)}")


@routes.route("/history/prune", methods=["POST"])
@has_any_authority(authorities=["superuser"])
def prune_history() -> Response:
    try:
        with ConfigAuditService() as audit_service:
            result = audit_service.consolidate_and_prune_history()
            return response_data(result)
    except Exception as ex:
        logger.error(f"Failed to prune configuration history: {ex}")
        return response_error(f"Failed to prune history: {str(ex)}")


@routes.route("/elasticsearch/connect", methods=["POST"])
@has_any_authority(authorities=["superuser"])
def connect_elasticsearch() -> Response:
    payload = request.get_json(silent=True)
    logging_conf = payload if isinstance(payload, dict) else None
    setup_service = ElasticsearchSetupService(logging_conf=logging_conf)
    result = setup_service.connect_and_setup()
    if result.get("ok"):
        return response_data(result)
    return response_error(result.get("error", "ELASTICSEARCH_CONNECTION_ERROR")), result.get("status_code", 502)


@routes.route("/dashboards/import", methods=["POST"])
@has_any_authority(authorities=["superuser"])
def import_dashboards() -> Response:
    payload = request.get_json(silent=True)
    logging_conf = payload if isinstance(payload, dict) else None
    setup_service = ElasticsearchSetupService(logging_conf=logging_conf)
    result = setup_service.import_dashboards()
    if result.get("ok"):
        return response_data(result)
    return response_error(result.get("error", "DASHBOARD_IMPORT_ERROR")), result.get("status_code", 502)


@routes.route("/nodes/heartbeat", methods=["POST"])
@has_any_authority(authorities=["superuser"], _internal=True)
def node_heartbeat() -> Response:
    payload = request.get_json(silent=True) or {}
    node_id = str(payload.get("node_id") or "").strip()
    if not node_id:
        return response_error("node_id is required"), 400
    key = node_id if node_id.startswith("node:") else f"node:{node_id}"
    node_data = {
        "status": payload.get("status") or "ACTIVE",
        "role": payload.get("role") or "replica",
        "scn": payload.get("scn"),
        "last_check": payload.get("last_check"),
        "version": payload.get("version"),
        "net_recv": payload.get("net_recv", 0),
        "net_send": payload.get("net_send", 0),
    }
    with NodeStatusDao() as node_dao:
        node_dao.register_node(key, node_data)
    return response_data({"status": "ok"})


@routes.route("/overview", methods=["GET"])
@has_any_authority(authorities=["viewer", "superuser"])
def system_overview() -> Response:
    overview = SystemOverviewService().get_overview()
    return response_data(overview)
