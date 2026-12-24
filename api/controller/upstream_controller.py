import json

from flask import Blueprint, request
from marshmallow import ValidationError

from api.repository.config_repository import ChangeDao
from api.repository.route_repository import RouteDao
from api.repository.upstream_repository import UpstreamDao, UpstreamStatesDao
from api.repository.service_repository import ServiceDao
from api.middleware.controllers.base_controller import (
    response_data,
    response_error,
    response_error_404,
    response_error_parse,
    response_data_removed,
    get_pagination,
    has_any_authority,
)
from api.middleware.socket_manager import emit_event

routes = Blueprint("upstream", __name__)


@routes.after_request
def after(response):
    if request.method in ["PUT", "POST", "DELETE", "PATCH"] and response.status_code in [200, 201]:
        with ChangeDao() as dao:
            if not dao.get_by_name("upstream"):
                dao.persist({"name": "upstream"})
            emit_event('tracking_evt')
    return response


@routes.route("", methods=["GET"])
@has_any_authority(authorities=["viewer", "superuser"])
def search():
    query = request.args.get("query") or request.args.get("q") or request.args.get("name") or request.args.get("search")
    healthy = request.args.get("healthy")
    protocol = request.args.get("protocol")
    in_use = request.args.get("in_use")
    with UpstreamDao() as dao, RouteDao() as route_dao:
        result = dao.search(
            query=query,
            pagination=get_pagination(),
            healthy=healthy,
            protocol=protocol,
            in_use=in_use,
        )
        if result["metadata"]["total_elements"] > 0:
            counts = route_dao.count_by_upstream_ids()
            for e in result["data"]:
                if "content" in e:
                    e.pop("content")
                uid = e.get("_id")
                e["in_use"] = (
                    counts.get(uid, counts.get(str(uid), 0))
                    if uid is not None
                    else 0
                )
            return response_data(result, dao.pageSchema)
        else:
            return response_error_404()


@routes.route("/<upstream_id>", methods=["GET"])
@has_any_authority(authorities=["viewer", "superuser"])
def get(upstream_id):
    with UpstreamDao() as dao, RouteDao() as route_dao:
        upstream = dao.get_by_id(upstream_id)
        if upstream:
            if "content" in upstream:
                upstream.pop("content")
            upstream["in_use"] = route_dao.count_by_upstream_id(upstream_id)
            return response_data(upstream, dao.schema)
        else:
            return response_error_404()


@routes.route("/<upstream_id>/states", methods=["GET"])
@has_any_authority(authorities=["viewer", "superuser"])
def get_states(upstream_id):
    with UpstreamStatesDao() as dao:
        states = dao.get_states_by_upstream_id(int(upstream_id))
        return response_data(states)


@routes.route("", methods=["POST"])
@has_any_authority(authorities=["superuser"])
def save():
    try:
        with UpstreamDao() as dao:
            if request.content_type and request.content_type.startswith('multipart/form-data'):
                metadata = request.files.get('metadata')
                raw_upstream = json.load(metadata.stream) if metadata else {}
                upstream = dao.json_load(raw_upstream)
                file = request.files.get('zipfile')
                if file:
                    upstream["content"] = file.read()
            else:
                upstream = dao.json_load(request.json)
            pk = dao.persist(upstream)
            saved = dao.get_by_id(pk) or upstream
            if 'content' in saved:
                saved.pop("content")
            return response_data(saved, dao.schema)
    except ValidationError as err:
        return response_error_parse(err)


@routes.route("/<upstream_id>", methods=["PUT"])
@has_any_authority(authorities=["superuser"])
def update(upstream_id):
    try:
        with UpstreamDao() as dao, UpstreamStatesDao() as states_dao:
            if request.content_type and request.content_type.startswith('multipart/form-data'):
                metadata = request.files.get('metadata')
                raw_upstream = json.load(metadata.stream) if metadata else {}
                upstream = dao.json_load(raw_upstream)
                file = request.files.get('zipfile')
                if file:
                    upstream["content"] = file.read()
            else:
                upstream = dao.json_load(request.json)
            dao.update_by_id(upstream_id, upstream)
            states_dao.delete_by_upstream_id(int(upstream_id))
            updated = dao.get_by_id(upstream_id) or upstream
            if 'content' in updated:
                updated.pop("content")
            return response_data(updated, dao.schema)
    except ValidationError as err:
        return response_error_parse(err)


@routes.route("/<upstream_id>", methods=["DELETE"])
@has_any_authority(authorities=["superuser"])
def delete(upstream_id):
    with UpstreamDao() as dao, RouteDao() as route_dao, ServiceDao() as service_dao:
        associated_routes = route_dao.get_by_upstream_id(upstream_id)
        if associated_routes:
            service_names = {}
            for rt in associated_routes:
                sid = rt.get("service_id")
                if sid is not None and sid not in service_names:
                    svc = service_dao.get_desc_by_id(sid)
                    service_names[sid] = svc.get("name") if svc else None
                rt["service_name"] = service_names.get(sid) if sid is not None else None

            first = associated_routes[0]
            route_name = first.get("route_name") or "Unknown"
            service_name = first.get("service_name")
            extra = f" and {len(associated_routes) - 1} more" if len(associated_routes) > 1 else ""
            if service_name:
                msg = f"Upstream in use by route '{route_name}' (service: {service_name}){extra}"
            else:
                msg = f"Upstream in use by route '{route_name}'{extra}"
            return response_error(
                msg,
                code=406,
                details={
                    "error_code": "UPSTREAM_IN_USE",
                    "route_count": len(associated_routes),
                    "route_id": first.get("route_id"),
                    "route_name": route_name,
                    "service_id": first.get("service_id"),
                    "service_name": service_name,
                    "routes": associated_routes[:10],
                },
            )
        r = dao.delete_by_id(upstream_id)
        if r:
            with UpstreamStatesDao() as states_dao:
                states_dao.delete_by_upstream_id(int(upstream_id))
            return response_data_removed(upstream_id)
        else:
            return response_error_404()
