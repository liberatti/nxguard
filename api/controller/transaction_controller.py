from datetime import datetime
import json
import sys
from flask import Blueprint, Response, request, stream_with_context

from api.middleware.controllers.base_controller import (
    response_data,
    response_error_404,
    get_pagination,
    has_any_authority,
)

from api.middleware.common_utils import replace_tz
from api.middleware.logging_manager import logger
from api.repository.transaction_repository import TransactionDao
from api.repository.config_repository import ConfigDao
from api.repository.seclang_repository import RuleCategoryDao, RuleDao
from api.repository.service_repository import ServiceDao
from api.services.elasticsearch_service import ElasticsearchService
import config as env_config
from config import DATETIME_FMT, COMMON_LOG_FORMATS

routes = Blueprint("trn", __name__)
_EXPORT_END = object()


def get_transaction_storage():
    try:
        with ConfigDao() as config_dao:
            active = config_dao.get_active()
            logging_conf = active.get("logging") if active else {}
            if logging_conf and logging_conf.get("mode") in ["elasticsearch"]:
                return ElasticsearchService(logging_conf)
    except Exception:
        pass
    return TransactionDao()


def parse_date(date_str, fallback):
    if not date_str:
        return fallback
    # Fast path for ISO-8601 strings
    if "T" in date_str or (
        len(date_str) >= 10 and date_str[4] == "-" and date_str[7] == "-"
    ):
        try:
            return replace_tz(datetime.fromisoformat(date_str.replace("Z", "+00:00")))
        except Exception:
            pass
    for fmt in COMMON_LOG_FORMATS:
        try:
            return replace_tz(datetime.strptime(date_str, fmt))
        except (ValueError, TypeError):
            continue
    return fallback


@routes.route("/stats/tpm", methods=["POST"])
@has_any_authority(authorities=["viewer", "superuser"])
def st_tpm():
    req = request.json or {}
    st_val = req.pop("logtime_start", None)
    ed_val = req.pop("logtime_end", None)
    st_date = parse_date(st_val, datetime.now(env_config.TZ))
    ed_date = parse_date(ed_val, datetime.now(env_config.TZ))

    filters = req.get("filters")
    with get_transaction_storage() as dao:
        tpm = dao.get_tpm(st_date, ed_date, filters=filters)
        if tpm:
            for s in tpm:
                dtj = s.pop("_id")
                dt = replace_tz(
                    datetime(
                        dtj["year"],
                        dtj["month"],
                        dtj["day"],
                        dtj["hour"],
                        dtj["minute"],
                    )
                )
                s.update({"logtime": dt.strftime(DATETIME_FMT)})
            return response_data(tpm)
        return response_data([])


def _build_rule_category_map():
    """Builds a {rule_code: {category_id, category_name, phase, provider}} lookup."""
    mapping = {}
    try:
        cats_by_id = {}
        with RuleCategoryDao() as cat_dao:
            res = cat_dao.get_all()
            for c in res.get("data", []) if isinstance(res, dict) else []:
                cid = str(c.get("_id") or "")
                if cid:
                    cats_by_id[cid] = {
                        "category_id": cid,
                        "category_name": c.get("name") or cid,
                        "phase": c.get("phase"),
                        "provider": c.get("provider") or "unknown",
                    }
        with RuleDao() as rule_dao:
            rs = rule_dao._query(f"SELECT code, _id, category_id FROM {rule_dao.table_name}", fetch=True) or []
            for r in rs:
                code = str(r.get("code") or r.get("_id") or "").strip()
                cid = str(r.get("category_id") or "").strip()
                if code and cid in cats_by_id:
                    mapping[code] = cats_by_id[cid]
    except Exception as ex:
        logger.warning(f"Failed to build rule category map: {ex}")
    return mapping


@routes.route("/stats/insights", methods=["POST"])
@has_any_authority(authorities=["viewer", "superuser"])
def st_insights():
    req = request.json or {}
    st_val = req.get("logtime_start")
    ed_val = req.get("logtime_end")
    st_date = parse_date(st_val, datetime.now(env_config.TZ))
    ed_date = parse_date(ed_val, datetime.now(env_config.TZ))

    filters = {}
    if req.get("service"):
        filters["service.name"] = req["service"]
    if req.get("route_name"):
        filters["route_name"] = req["route_name"]
    if req.get("sensor"):
        filters["sensor.name"] = req["sensor"]
    if req.get("audit_mode"):
        filters["audit.mode"] = req["audit_mode"]
    if req.get("decision") and str(req["decision"]).lower() != "all":
        filters["action"] = str(req["decision"]).lower()

    rule_cat_map = _build_rule_category_map()
    with ServiceDao() as service_dao:
        detection_only_routes = service_dao.get_detection_only_routes_grouped_by_service(
            service_name=req.get("service"),
            route_name=req.get("route_name"),
            sensor_name=req.get("sensor"),
        )
    with get_transaction_storage() as dao:
        insights = dao.get_security_insights(
            dt_start=st_date,
            dt_end=ed_date,
            filters=filters or None,
            rule_cat_map=rule_cat_map,
        )
        insights["detection_only_routes"] = detection_only_routes
        return response_data(insights)


@routes.route("/<trn_id>", methods=["GET"])
@has_any_authority(authorities=["viewer", "superuser"])
def get(trn_id):
    with get_transaction_storage() as dao:
        trn = dao.get_by_id(trn_id)
        if trn:
            return response_data(trn, dao.schema)
        return response_error_404()


@routes.route("", methods=["POST"])
@has_any_authority(authorities=["viewer", "superuser"])
def search():
    req = request.json or {}
    st_val = req.pop("logtime_start", None)
    ed_val = req.pop("logtime_end", None)
    st_date = parse_date(st_val, datetime.now(env_config.TZ))
    ed_date = parse_date(ed_val, datetime.now(env_config.TZ))

    filters = req.get("filters")
    _pagination = get_pagination()
    with get_transaction_storage() as dao:
        result = dao.get_all(
            _pagination,
            dt_start=st_date,
            dt_end=ed_date,
            filters=filters,
        )
        return response_data(result, dao.pageSchema)


@routes.route("/export", methods=["POST"])
@has_any_authority(authorities=["viewer", "superuser"])
def export_json():
    """Streams all transactions matching the query filters as a JSON array attachment."""
    req = request.json or {}
    st_val = req.pop("logtime_start", None)
    ed_val = req.pop("logtime_end", None)
    st_date = parse_date(st_val, datetime.now(env_config.TZ))
    ed_date = parse_date(ed_val, datetime.now(env_config.TZ))
    filters = req.get("filters")

    timestamp = datetime.now(env_config.TZ).strftime("%Y%m%d-%H%M%S")
    headers = {
        "Content-Disposition": f'attachment; filename="nxguard-transactions-{timestamp}.json"',
        "Cache-Control": "no-store",
    }

    dao = get_transaction_storage()
    dao.__enter__()
    it = None
    try:
        it = iter(dao.iter_all(dt_start=st_date, dt_end=ed_date, filters=filters))
        first_item = next(it, _EXPORT_END)
    except Exception:
        if it is not None and hasattr(it, "close"):
            it.close()
        dao.__exit__(*sys.exc_info())
        raise

    if first_item is _EXPORT_END:
        if hasattr(it, "close"):
            it.close()
        dao.__exit__(None, None, None)
        return Response("[]\n", mimetype="application/json", headers=headers)

    def generate():
        try:
            yield "[\n"
            dumped = dao.schema.dump(first_item) if dao.schema else first_item
            yield json.dumps(dumped, ensure_ascii=False, indent=2, default=str)
            for item in it:
                dumped = dao.schema.dump(item) if dao.schema else item
                yield ",\n" + json.dumps(dumped, ensure_ascii=False, indent=2, default=str)
            yield "\n]\n"
        finally:
            if hasattr(it, "close"):
                it.close()
            dao.__exit__(None, None, None)

    return Response(
        stream_with_context(generate()),
        mimetype="application/json",
        headers=headers,
    )
