---
name: gateway-engine-change
description: Use when changing NGINX/OpenResty or ModSecurity templates, LuaJIT gateway modules, SecLang parsers, OWASP CRS integration, rendered gateway configuration, Dockerfile build stages, or RPM specs in packaging/rpm/.
---

# Change the gateway engine and packaging

Gateway and packaging changes affect live traffic, false-positive rates, availability, and multi-distro builds. Keep edits focused and validate them before operational use.

1. Read `.agents/rules/gateway-engine.md` and locate the source of truth in
   `engine/templates/` (`nginx/`, `modsec/`, `lua/`, `ai/`), `engine/lua/nxguard/`,
   `engine/seclang/`, `engine/elasticsearch/`, `engine/render.py`, `engine/build.py`,
   or `engine/admin.py`. Trace related callers and template contexts; never edit
   generated runtime files directly.
2. Check exact NGINX, LuaJIT2/OpenResty modules, ModSecurity v3, and OWASP CRS v4
   versions and compile flags in `Dockerfile`, `packaging/rpm/*.spec`, `README.md`, and
   `README-DEV.md`. Do not assume features from newer upstream releases are available.
3. For SecLang / ModSecurity rules and categories, respect the reserved ID ranges in
   `README.md` (`10,000-10,999` engine control rules, `11,000-11,999` custom rules,
   `1-899` custom categories, `900-999` CRS categories). Review phase, scope, actions,
   exclusions, anomaly thresholds, false-positive impact, and gateway availability.
4. When modifying `Dockerfile` or `packaging/rpm/*.spec`, preserve compatibility across
   Enterprise Linux **EL9** and **EL10** (`EL_VERSION=9` and `EL_VERSION=10`) and
   multi-arch (`x86_64`, `aarch64`) builds — including 64-bit library paths
   (`%{_libdir}` / `lib64` vs `lib`), Python 3.12 on EL9 AppStream, and dynamic
   `_version`, `_release`, and `dist` macros.
5. Validate changes in an authorized local environment (never against third-party
   targets):
   - For Python engine/parser changes, run `flake8 engine/`.
   - For rendered config and SecLang rules, validate with engine tools (`nginx -t`,
     `modsec-rules-check`) and test benign + detection cases (see `README-DEV.md`) when
     available.
   - For `Dockerfile` and RPM packaging changes, run `docker buildx build --check` and
     test the affected stage or `.spec` build when feasible.
   - State explicitly any runtime or compilation check that could not be performed;
     textual inspection alone is not a WAF or engine test.
6. Do not apply configuration, restart shared services, or publish images/packages
   without explicit authorization.
