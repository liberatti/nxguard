---
trigger: always_on
---

# Secure development

IPXA is IP reputation queries, GeoIP lookups, and integration with 15+ Real-time Blackhole Lists (RBLs). Apply these safeguards to new and modified code:

- Never commit credentials, JWT secret keys, TLS certificates, or personal data.
  Use the project's configuration mechanisms (`config.py` / environment variables) and identify secrets that operators must provide.
  Ensure all Gunicorn workers share a consistent `JWT_SECRET_KEY` via environment configuration.
- Keep JWT `access_token` values in frontend memory only (`OAuthService`); never persist
  tokens in `localStorage` or `sessionStorage`. Store `refresh_token` in an `HttpOnly`
  cookie (`nxg_refresh_token`, `SameSite=Lax`, `Secure` on HTTPS, scoped to
  `${APP_CONTEXT}/api/oauth`) rotated on `/api/oauth/token` and cleared on `DELETE /api/oauth/logout`,
  sending `withCredentials: true` on auth requests.
- In HTTP interceptors (`JwtInterceptor`), trigger token refresh and `/signin` redirect only on
  `401` (unauthenticated/expired token). Never refresh tokens or redirect to login on `403`
  (forbidden); propagate `403` responses and display the authorization error to the user.
- Validate inputs at application boundaries. Preserve authentication, authorization,
  certificate validation, size limits, and existing security controls.
- Do not weaken CORS, TLS, JWT, or WAF controls to make tests pass.
- Do not expose stack traces, secrets, or sensitive request data in responses or logs.
  When touching existing flows, do not expand exposure; keep errors consistent with
  the API contract.
- Mask sensitive headers in audit logs. Avoid recording request bodies unless the
  feature requires it and appropriate protection is in place.
- Keep dependency manifests and lockfiles consistent. Prefer supported versions and
  add dependencies only when justified.

Do not make unrelated security refactors without authorization.
