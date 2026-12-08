from typing import Dict

import bcrypt
import jwt
from api.middleware.controllers.base_controller import (
    response_data,
    response_error_parse,
    response_error_401,
    response_ok,
)
from api.middleware.jwt_manager import JWTManager, REFRESH_TOKEN_COOKIE
from flask import Blueprint, make_response, request, Response
from marshmallow import ValidationError

from api.model.oauth_model import OIDCToken
from api.repository.oauth_repository import UserDao
from config import APP_CONTEXT, JWT_EXPIRE

routes = Blueprint("oauth", __name__)
REFRESH_COOKIE_MAX_AGE = 24 * 3600


def _refresh_cookie_path() -> str:
    return f"{APP_CONTEXT.rstrip('/')}/api/oauth"


def _set_refresh_cookie(resp: Response, token_value: str) -> None:
    resp.set_cookie(
        REFRESH_TOKEN_COOKIE,
        value=token_value,
        max_age=REFRESH_COOKIE_MAX_AGE,
        httponly=True,
        samesite="Lax",
        secure=request.is_secure,
        path=_refresh_cookie_path(),
    )


def _clear_refresh_cookie(resp: Response) -> None:
    resp.delete_cookie(
        REFRESH_TOKEN_COOKIE,
        httponly=True,
        samesite="Lax",
        secure=request.is_secure,
        path=_refresh_cookie_path(),
    )


@routes.route("/401", methods=["GET"])
def forbidden() -> Response:
    return response_error_401()


@routes.route("/token", methods=["GET"])
def refresh_token() -> Response:
    jwt_mgr = JWTManager.get_current_instance()
    try:
        r_token = jwt_mgr.get_refresh_token_from_request()
        if not r_token:
            return response_error_401("Missing refresh token")

        payload = jwt_mgr.decode(r_token)
        with UserDao() as user_dao:
            user = user_dao.get_by_id(payload["sub"])
        if not user:
            return response_error_401(f"Authorization failed for {payload['sub']}")

        tokens = _create_oidc_token(user)
        resp = make_response(response_data(tokens, schema=OIDCToken()))
        _set_refresh_cookie(resp, tokens["refresh_token"])
        return resp
    except jwt.ExpiredSignatureError:
        return response_error_401("Refresh token expired")
    except jwt.InvalidTokenError:
        return response_error_401("Invalid refresh token")
    except Exception:
        return response_error_401("Invalid refresh token")


@routes.route("/login", methods=["POST"])
def login() -> Response:
    try:
        with UserDao() as dao:
            user_dict = dao.json_load(request.json)
            user = dao.get_by_email(user_dict["email"])
            if user and bcrypt.checkpw(
                user_dict["password"].encode("utf8"), user["password"].encode("utf8")
            ):
                tokens = _create_oidc_token(user)
                resp = make_response(response_data(tokens, schema=OIDCToken()))
                _set_refresh_cookie(resp, tokens["refresh_token"])
                return resp

            return response_error_401("Sign in failed")
    except ValidationError as err:
        return response_error_parse(err)


@routes.route("/logout", methods=["DELETE"])
def logout() -> Response:
    resp = make_response(response_ok("Logged out"))
    _clear_refresh_cookie(resp)
    return resp


def _create_oidc_token(user: Dict) -> Dict:
    if "password" in user:
        user.pop("password")
    return {
        "access_token": JWTManager.get_current_instance().create_access_token(
            user["_id"], authorities=[user["role"]], profile=user
        ),
        "refresh_token": JWTManager.get_current_instance().create_refresh_token(
            user["_id"]
        ),
        "expires_in": JWT_EXPIRE,
        "token_type": "bearer",
    }
