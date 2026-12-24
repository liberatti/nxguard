from api.repository.config_repository import ChangeDao
from flask import Blueprint, request, Response
from marshmallow import ValidationError

from api.middleware.controllers.base_controller import (
    response_data,
    response_error,
    response_error_403,
    response_error_404,
    response_error_parse,
    response_data_removed,
    has_any_authority,
)
from api.middleware.socket_manager import emit_event

from api.repository.seclang_repository import RuleCategoryDao, RuleDao
from api.repository.sensor_repository import SensorDao
from api.services.rulecat_archive_service import RulecatArchiveError, RulecatArchiveService
from engine.seclang.seclang_schema import RuleCategorySchema

routes = Blueprint("rulecat", __name__)


def _persist_category_rules(
    cat_id: str, rules: list, default_phase: int, clear_existing: bool = False
) -> None:
    """Replaces or inserts rules for a rule category."""
    with RuleDao() as rule_dao:
        if clear_existing:
            rule_dao.delete_by_category(cat_id)
        for idx, r in enumerate(rules, 1):
            r_code = r.get("code") or r.get("_id")
            if r_code:
                r_id = str(r_code)
                rule_data = {
                    "_id": r_id,
                    "code": int(r_code),
                    "category_id": cat_id,
                    "schema_type": r.get("schema_type") or "SecRule",
                    "raw": r.get("raw") or "",
                    "attachment": r.get("attachment"),
                    "action": r.get("action") or "pass",
                    "scope": r.get("scope") or [],
                    "tags": r.get("tags") or [],
                    "msg": r.get("msg") or "",
                    "logdata": r.get("logdata"),
                    "severity": r.get("severity"),
                    "phase": r.get("phase") or default_phase or 1,
                    "seq": r.get("seq") or idx,
                    "comment": r.get("comment") or "",
                }
                rule_dao.persist(rule_data)


@routes.after_request
def after(response: Response) -> Response:
    """
    Track changes after rule category modifications.
        response: The Flask response object
    Returns:
        Response: The modified response object
    """
    if request.path.rstrip("/").endswith("/import"):
        return response
    if request.method in [
        "PUT",
        "POST",
        "DELETE",
        "PATCH",
    ] and response.status_code in [200, 201]:
        with ChangeDao() as dao:
            if not dao.get_by_name("rulecat"):
                dao.persist({"name": "rulecat"})
            emit_event("tracking_evt")
    return response


@routes.route("/<cat_id>", methods=["GET"])
@has_any_authority(authorities=["viewer", "superuser"])
def get(cat_id: str) -> Response:
    """
    Retrieve a specific rule category by ID.

    Args:
        cat_id: The unique identifier of the rule category

    Returns:
        Response: JSON response containing the rule category data or 404 error
    """
    with RuleCategoryDao() as dao:
        cat = dao.get_by_id(cat_id)
        if not cat:
            return response_error_404()
        return response_data(cat, dao.schema)


@routes.route("/by_name/<cat_name>", methods=["GET"])
@has_any_authority(authorities=["viewer", "superuser"])
def get_by_name(cat_name: str) -> Response:
    """
    Retrieve a rule category by name.

    Args:
        cat_name: The name of the rule category

    Returns:
        Response: JSON response containing the rule category data or 404 error
    """
    with RuleCategoryDao() as dao:
        cat = dao.get_by_name(cat_name)
        if not cat:
            return response_error_404()
        return response_data(cat, dao.schema)


@routes.route("", methods=["GET"])
@has_any_authority(authorities=["viewer", "superuser"])
def search() -> Response:
    """
    Search rule categories by name and phases.

    Returns:
        Response: JSON response containing the matching rule categories
    """
    name = request.args.get("name", type=str, default=None)
    phases_raw = request.args.getlist("phases")
    include_system = str(request.args.get("include_system", "")).strip().lower() in ("1", "true", "yes")
    phases = []
    for p in phases_raw:
        for item in str(p).split(","):
            item = item.strip()
            if item.isdigit():
                phases.append(int(item))

    with RuleCategoryDao() as dao:
        if name and phases:
            result = dao.get_by_name_and_phases(name, phases, include_system=include_system)
        elif name:
            result = dao.get_by_name_and_phases(name, [], include_system=include_system)
        elif phases:
            result = dao.get_by_phases(phases, include_system=include_system)
        else:
            result = dao.get_by_phases(None, include_system=include_system)
        return response_data(result, RuleCategorySchema(many=True))


@routes.route("", methods=["POST"])
@has_any_authority(authorities=["superuser"])
def save() -> Response:
    """
    Create a new rule category.

    Returns:
        Response: JSON response containing the created rule category or error message
    """
    try:
        with RuleCategoryDao() as dao:
            cat_dict = dao.json_load(request.json)
            raw_id = cat_dict.get("_id")
            clean_id = str(raw_id).strip() if raw_id is not None else ""
            existing_by_name = (
                dao.get_by_name_ci(cat_dict.get("name"), dependents=False)
                if not clean_id
                else None
            )

            if existing_by_name:
                if existing_by_name.get("srctype") == "feed":
                    return response_error_403(
                        "Categories with srctype 'feed' are read-only and cannot be modified"
                    )
                existing_id = str(existing_by_name["_id"])
                cat_dict["_id"] = existing_id
                cat_dict["srctype"] = "user"
                if not cat_dict.get("provider"):
                    cat_dict["provider"] = "user"
                cat_dict["system"] = bool(cat_dict.get("system", False))
                if cat_dict.get("seq") is None and existing_by_name.get("seq") is not None:
                    cat_dict["seq"] = existing_by_name["seq"]
                rules = cat_dict.pop("rules", None)
                dao.update_by_id(existing_id, cat_dict)
                if rules is not None:
                    _persist_category_rules(
                        existing_id,
                        rules,
                        cat_dict.get("phase") or 1,
                        clear_existing=True,
                    )
                updated = dao.get_by_id(existing_id) or cat_dict
                return response_data(updated, dao.schema)

            if not clean_id:
                try:
                    clean_id = dao.get_next_user_id()
                except ValueError as err:
                    return response_error(str(err), code=400)
            cat_dict["_id"] = clean_id

            if dao.get_by_id(clean_id, dependents=False):
                return response_error("Category ID already exists", code=409)

            if cat_dict.get("seq") is None:
                cat_dict["seq"] = dao.get_next_seq()

            cat_dict["srctype"] = "user"
            if not cat_dict.get("provider"):
                cat_dict["provider"] = "user"
            cat_dict["system"] = bool(cat_dict.get("system", False))

            rules = cat_dict.pop("rules", None)
            pk = dao.persist(cat_dict)
            if rules:
                _persist_category_rules(
                    pk, rules, cat_dict.get("phase") or 1, clear_existing=False
                )
            saved = dao.get_by_id(pk) or cat_dict
            return response_data(saved, dao.schema)
    except ValidationError as err:
        return response_error_parse(err)


@routes.route("/<cat_id>", methods=["PUT"])
@has_any_authority(authorities=["superuser"])
def update(cat_id: str) -> Response:
    """
    Update an existing rule category.

    Args:
        cat_id: The unique identifier of the rule category to update

    Returns:
        Response: JSON response containing the updated rule category or error message
    """
    try:
        with RuleCategoryDao() as dao:
            existing = dao.get_by_id(cat_id, dependents=False)
            if not existing:
                return response_error_404()
            if existing.get("srctype") == "feed":
                return response_error_403(
                    "Categories with srctype 'feed' are read-only and cannot be modified"
                )
            cat_dict = dao.json_load(request.json)
            cat_dict["srctype"] = "user"
            if not cat_dict.get("provider"):
                cat_dict["provider"] = "user"
            if cat_dict.get("seq") is None and existing.get("seq") is not None:
                cat_dict["seq"] = existing["seq"]
            rules = cat_dict.pop("rules", None)
            dao.update_by_id(cat_id, cat_dict)
            if rules is not None:
                _persist_category_rules(
                    cat_id,
                    rules,
                    cat_dict.get("phase") or 1,
                    clear_existing=True,
                )
            updated = dao.get_by_id(cat_id) or cat_dict
            return response_data(updated, dao.schema)
    except ValidationError as err:
        return response_error_parse(err)


@routes.route("/<cat_id>", methods=["DELETE"])
@has_any_authority(authorities=["superuser"])
def delete(cat_id: str) -> Response:
    """
    Delete a rule category.

    Args:
        cat_id: The unique identifier of the rule category to delete

    Returns:
        Response: Success message or 404 error response
    """
    with RuleCategoryDao() as dao, SensorDao() as sensor_dao:
        cat = dao.get_by_id(cat_id, dependents=False)
        if not cat:
            return response_error_404()
        if cat.get("srctype") == "feed":
            return response_error_403(
                "Categories with srctype 'feed' are read-only and cannot be deleted"
            )

        cat_name = cat.get("name")
        target_refs = {str(ref) for ref in (cat_id, cat_name) if ref}
        sensor_list = sensor_dao.get_all()
        used_by = []
        for sensor in (sensor_list or {}).get("data") or []:
            sensor_cats = {
                str(c.get("name") or c.get("_id")) if isinstance(c, dict) else str(c)
                for c in (sensor.get("categories") or [])
                if c is not None
            }
            if target_refs & sensor_cats:
                used_by.append(
                    {
                        "_id": sensor.get("_id"),
                        "name": sensor.get("name", "Unknown"),
                    }
                )

        if used_by:
            sensor_names = ", ".join(
                f"{s['name']} (ID: {s['_id']})" for s in used_by
            )
            return response_error(
                f"Rule category in use by sensor(s): {sensor_names}",
                code=406,
                details={"sensors": used_by},
            )

        dao.delete_by_id(cat_id)
        return response_data_removed(cat_id)


@routes.route("/<cat_id>/export", methods=["GET"])
@has_any_authority(authorities=["viewer", "superuser"])
def export_zip(cat_id: str) -> Response:
    """Export a rule category as a SecLang .zip archive (.conf + referenced .data files)."""
    with RuleCategoryDao() as dao:
        cat = dao.get_by_id(cat_id, dependents=True)
        if not cat:
            return response_error_404()
        zip_bytes, filename = RulecatArchiveService.export_category_zip(cat)
        return Response(
            zip_bytes,
            mimetype="application/zip",
            headers={
                "Content-Disposition": f'attachment; filename="{filename}"',
                "Content-Length": str(len(zip_bytes)),
                "Cache-Control": "no-store",
            },
        )


@routes.route("/import", methods=["POST"])
@has_any_authority(authorities=["superuser"])
def import_zip() -> Response:
    """Parse an uploaded SecLang .zip archive into category metadata and rules."""
    uploaded = request.files.get("file")
    if not uploaded:
        return response_error("MISSING_FILE")

    try:
        parsed = RulecatArchiveService.parse_category_zip(uploaded.read())
        with RuleCategoryDao() as dao:
            existing = dao.get_by_name_ci(parsed.get("name"), dependents=False)
            if existing:
                if existing.get("srctype") == "feed":
                    return response_error_403(
                        "Categories with srctype 'feed' are read-only and cannot be modified"
                    )
                parsed["_id"] = existing["_id"]
                parsed["srctype"] = existing.get("srctype") or "user"
                if parsed.get("seq") is None and existing.get("seq") is not None:
                    parsed["seq"] = existing["seq"]
        return response_data(parsed)
    except RulecatArchiveError as exc:
        return response_error(exc.code)
