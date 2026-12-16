# 🛠️ NXGuard — Developer & Maintainer Guide

This document covers internal architecture, local development workflows, RPM/Docker build pipelines, WAF benchmarking, and the automated CI/CD release lifecycle for **NXGuard**.

For product overview, screenshots, and quick deployment instructions, see **[README.md](README.md)**.

---

## 📂 Repository Structure

```text
nxguard/
├── api/                    # Flask REST API, Socket.IO, schemas, services & DuckDB repositories
│   ├── controller/         # HTTP endpoints, request validation, authentication & responses
│   ├── middleware/         # Auth decorators, DuckDB DAO & common utilities
│   ├── model/              # Marshmallow schemas, DTOs & validation rules
│   ├── repository/         # DuckDB SQL persistence & schema initialization
│   ├── services/           # Business logic, config audit/DeepDiff, AI & external integrations
│   └── tools/              # Operational tasks (SSL/ACME, log ingestion/purging, cluster sync)
├── engine/                 # Gateway configuration generator & Lua runtime modules
│   ├── elasticsearch/      # Elasticsearch index templates & seed mappings
│   ├── lua/nxguard/        # LuaJIT gateway modules (WAF, GeoIP/RBL via IPXA, healthchecks, metrics)
│   ├── templates/          # Jinja2 templates for NGINX & ModSecurity configuration
│   └── render.py           # Configuration rendering coordinator
├── packaging/
│   └── rpm/                # RPM spec files (nxguard-engine, nxguard-admin, nxguard-crs, ssdeep, yajl)
├── web/                    # Angular 22 management console (Angular Material, RxJS, ngx-translate)
│   ├── app/                # Standalone components, views, services, guards & interceptors
│   └── assets/i18n/        # Localization bundles (en_US.json, pt_BR.json)
├── .github/workflows/      # GitHub Actions CI/CD pipelines (develop, release, pages, cache cleanup)
├── Dockerfile              # Multi-stage build (engine, frontend, admin, rpms export & runtime)
├── docker-compose.yml      # Local development stack (NXGuard, IPXA, Elasticsearch, Kibana)
├── cli.py                  # Operational CLI entrypoints & container healthchecks
├── config.py               # Environment & runtime configuration constants
└── main.py                 # Application bootstrap
```

### Architectural Boundaries

- **Backend Layers (`api/`)**: Dependencies flow strictly downward (`controller` &rarr; `services` / `tools` &rarr; `repository` &rarr; `model`). SQL queries remain encapsulated inside `api/repository/` via `DuckDAO`, while Marshmallow schemas in `api/model/` stay free of I/O.
- **Gateway Rendering (`engine/`)**: Always treat `engine/templates/` and `engine/lua/nxguard/` as the source of truth; `engine/render.py` renders runtime gateway files dynamically from the active configuration state.
- **Frontend (`web/`)**: Built with Angular 22 standalone components and Angular Material. Keep `web/assets/i18n/en_US.json` and `web/assets/i18n/pt_BR.json` strictly synchronized whenever UI labels change.

---

## 💻 Local Development

### 1. Local Stack via Docker Compose

`docker-compose.yml` provisions a complete local environment including **NXGuard**, **IPXA**, **Elasticsearch**, and **Kibana**:

```bash
docker compose up -d --build
```

| Service | Local Endpoint | Notes |
|:--------|:---------------|:------|
| **NXGuard Console & API** | `http://localhost:5000/nxg` | Default login: `admin@nxguard.local` / `admin` |
| **NXGuard HTTP / HTTPS Proxy** | `http://localhost:8080` / `https://localhost:8443` | Data-plane ports mapped from `80` / `443` |
| **Elasticsearch** | `http://localhost:9200` | Optional remote logging target |
| **Kibana** | `http://localhost:5601` | Optional analytics dashboard |

> [!TIP]
> During backend or Lua development, uncomment the volume mounts under `services.api.volumes` in `docker-compose.yml` to test live changes inside the container without rebuilding the full image.

### 2. Frontend Build (`web/`)

Requires **Node.js 22+**:

```bash
cd web
npm install --legacy-peer-deps
npm run build
```

For interactive frontend development with live reload:

```bash
cd web
npm start
```

### 3. Backend Code Quality & Linting

Requires **Python 3.12+**:

```bash
python -m pip install --upgrade pip
pip install flake8 -r requirements.txt

flake8 . --exclude=web --count --select=E9,F63,F7,F82 --show-source --statistics
flake8 . --exclude=web --count --exit-zero --max-complexity=50 --max-line-length=256 --statistics
```

---

## 📦 Multi-Stage Docker & RPM Packaging

The `Dockerfile` coordinates compilation and packaging across isolated stages:

1. **`build_engine`**: Compiles `yajl` (`2.1.0`), `ssdeep` (`2.14.1`), OWASP CRS (`4.25.2`), Lua `5.1.5`, LuaJIT2, ModSecurity `v3.0.14`, NGINX `1.31.9` (with OpenResty Lua, AJP, and ModSecurity dynamic modules), and LuaRocks dependencies into RPMs.
2. **`build_frontend`**: Compiles the Angular production bundle (`web/dist`).
3. **`build_admin`**: Packages the Flask backend, Python `site-packages` (Python 3.12), gateway Lua scripts, and compiled frontend static assets into `nxguard-admin`.
4. **`rpms`**: Scratch export stage containing all built `.rpm` artifacts from `build_engine` and `build_admin`.
5. **`main`**: Minimal Rocky Linux runtime image with the generated RPMs installed under `/opt/nxguard`.

### Building the Runtime Container Image

```bash
docker buildx build --target main -t liberatti/nxguard:dev .
```

### Exporting RPM Packages Locally (EL9 & EL10)

You can compile and export RPM packages for **Enterprise Linux 9** (`el9`) or **Enterprise Linux 10** (`el10`) using Docker Buildx:

```bash
# Export EL10 RPMs
docker buildx build \
  --target rpms \
  --build-arg EL_VERSION=10 \
  --build-arg RPM_DIST=.el10 \
  --build-arg RPM_VERSION=1.0.9 \
  --build-arg RPM_RELEASE=1 \
  --output type=local,dest=./dist/rpms/el10 \
  .

# Export EL9 RPMs
docker buildx build \
  --target rpms \
  --build-arg EL_VERSION=9 \
  --build-arg RPM_DIST=.el9 \
  --build-arg RPM_VERSION=1.0.9 \
  --build-arg RPM_RELEASE=1 \
  --output type=local,dest=./dist/rpms/el9 \
  .
```

---

## 🧪 WAF Security Validation

> [!NOTE]
> When modifying engine templates (`engine/templates/`) or custom rule validators, always follow the reserved ModSecurity rule and category ID ranges documented in **[README.md — WAF Rule ID Ranges](README.md#-waf-rule-id-ranges)** to avoid collisions.

### Benchmarking with GoTestWAF

Validate WAF detection rates and false-positive behavior against a running local gateway instance using **GoTestWAF**:

```bash
docker run --rm \
  --shm-size=2g \
  --add-host localhost:host-gateway \
  -v "${PWD}:/app/reports" \
  wallarm/gotestwaf \
  --addDebugHeader \
  --url=http://localhost:8080/ipxa/ \
  --blockStatusCodes=403 \
  --reportFormat=html \
  --noEmailReport \
  --nonBlockedAsPassed
```

To run only the false-positive test suite, add `--testSet=false-pos`. Reference inspection profile used for baseline evaluation:

```yaml
inspection:
  score:
    inbound: 5
    outbound: 10
  level: 3
```

### Attack Load Simulation with Locust

Simulate sustained mixed traffic (legitimate requests alongside OWASP CRS / GoTestWAF attack payloads) against both direct `perf-backend` NGINX (`http://localhost:8081/perf-test,http://localhost:8082/perf-test`) and NXGuard (`http://localhost:8080/perf-test`) using `tests/locust_attack.py` to compare response-time overhead, blocked-request counts, and false positives under load:

```bash
# Install Locust
pip install locust

# True latency benchmark (below CPU saturation — recommended, 100 concurrent users on 4 workers)
nice -n 10 taskset -c 4-5 locust -f tests/locust_attack.py --processes 2 --headless -u 100 -r 40 -t 1m --reset-stats --only-summary

# Peak throughput / saturation stress test (pushes the 4 pinned cores to capacity)
nice -n 10 taskset -c 4-5 locust -f tests/locust_attack.py --processes 2 --headless -u 200 -r 40 -t 1m --reset-stats --only-summary
```

> **CPU Isolation & Latency Tip:** When running Locust and Docker on the same Linux host, `docker-compose.yml` pins `main` to `cpuset: "0-3"` (matching `NGINX_WORKER_PROCESSES=4`) and mounts `/opt/nxguard/temp` and `/opt/nxguard/logs` on `tmpfs`, while ModSecurity uses `SecAuditLogType Concurrent` to avoid serial audit-log lock contention under high block rates. Pairing `taskset -c 4-5` + `nice -n 10` prevents Locust from competing with NGINX/ModSecurity workers, `--processes 2` avoids saturating a single Python `gevent` loop, and `--only-summary` cuts periodic terminal rendering overhead. Keeping concurrency below CPU saturation (`-u 100` on 4 workers with the default `0.10–0.30s` wait) measures real WAF latency without CPU queuing delay, while `-u 200` pushes the 4 cores to saturation to measure peak `req/s`. Adjust the `cpuset` / `taskset` core ranges according to `nproc` on your machine.

To amplify official GoTestWAF testcases instead of only using built-in vectors, extract the YAML testcases from the `wallarm/gotestwaf` image and pass `NXG_GOTESTWAF_DIR`:

```bash
mkdir -p /tmp/gtw-testcases
docker run --rm --entrypoint sh -v /tmp/gtw-testcases:/out wallarm/gotestwaf -c "cp -r /app/testcases/* /out/"
NXG_GOTESTWAF_DIR=/tmp/gtw-testcases nice -n 10 taskset -c 4-5 locust -f tests/locust_attack.py --processes 2 --headless -u 100 -r 40 -t 1m --reset-stats --only-summary
```

When the test stops, Locust prints a side-by-side Direct NGINX vs NXGuard comparison (response-time overhead for Min, Avg, p50, p95, p99, Max, plus attacks blocked and legitimate pass rate for each target). When `NXG_UPDATE_DOCS=1`, it also refreshes the `README.md` comparison table + `docker-compose.yml` Test Setup, `.github/pages/src/assets/locust_attack_benchmark.svg`, and `.github/pages/src/assets/i18n/{en_US,pt_BR}.json`.

| Variable | Default | Description |
|---|---|---|
| `NXG_DIRECT_URL` | `http://localhost:8081/perf-test,http://localhost:8082/perf-test` | Direct NGINX backend URL(s), comma-separated for multi-replica targets |
| `NXG_GATEWAY_URL` | `http://localhost:8080/perf-test` | NXGuard-proxied URL (`NXG_ATTACK_URL` is accepted as a legacy alias) |
| `NXG_ATTACK_RATIO` | `0.30` | Share of requests that carry attack payloads (`0.0`–`1.0`) |
| `NXG_BLOCK_CODES` | `403` | Comma-separated HTTP status codes considered blocked |
| `NXG_WAIT_MIN` | `0.10` | Minimum wait time between requests (seconds) |
| `NXG_WAIT_MAX` | `0.30` | Maximum wait time between requests (seconds) |
| `NXG_IP_POOL_SIZE` | `200` | Number of simulated attacker/client IPs via `X-Forwarded-For` (`0` disables) |
| `NXG_GOTESTWAF_DIR` | *(empty)* | Optional directory with GoTestWAF `.yml`/`.yaml` testcases to include |
| `NXG_UPDATE_DOCS` | `1` | Automatically update `README.md`, `locust_attack_benchmark.svg`, and `.github/pages` metrics on exit (`0` disables) |
| `NXG_BENCH_WORKERS` | *(from `docker-compose.yml`)* | Override the NGINX worker count recorded in generated attack docs |
| `NXG_BENCH_MEMORY` | *(from `docker-compose.yml`)* | Override the container memory limit recorded in generated attack docs |

---

## 🔄 Release & CI/CD Workflow

NXGuard follows an automated release lifecycle managed by GitHub Actions workflows in `.github/workflows/`:

```mermaid
flowchart LR
    A["Push to v1.0.x-rc / v*-fix"] --> B["CI / develop"]
    B --> C["Docker Hub: liberatti/nxguard:v1.0.x-rc"]
    B --> K["RPM Artifacts: el9 & el10 (x86_64, aarch64)"]
    C --> D["Pull Request to main"]
    D --> E["PR Merged"]
    E --> F["CI / main"]
    F --> G["Docker Hub: v1.0.x & latest"]
    F --> H["Git Tag: v1.0.x"]
    F --> I["Delete source branch"]
    F --> J["GitHub Release (EL9/EL10 RPMs) & Close Milestone"]
```

### 1. Release Candidate & Hotfix Branches (`develop-flow.yml`)

Triggered on `push` or `pull_request` targeting `v*-rc` or `v*-fix` branches (e.g., `v1.0.9-rc`):
- **Code Check & Lint**: Runs `flake8` syntax and complexity checks on Python 3.12.
- **Multi-Architecture Docker Build**: Builds `liberatti/nxguard` across `linux/amd64` and `linux/arm64`.
- **Multi-Version RPM Matrix**: Compiles RPM packages (`packaging/rpm/*.spec`) for **EL9** and **EL10** across `x86_64` and `aarch64` and uploads workflow artifacts (`rpms-el9-x86_64`, `rpms-el9-aarch64`, `rpms-el10-x86_64`, `rpms-el10-aarch64`).
- **Pre-Release Docker Tag**: On `push`, merges and publishes the multi-arch manifest to Docker Hub under the branch name without touching `latest`:
  ```bash
  docker pull liberatti/nxguard:v1.0.9-rc
  ```

### 2. Production Release on Merge to `main` (`release-flow.yml`)

Triggered when a Pull Request from `vMAJOR.MINOR.PATCH-rc` or `vMAJOR.MINOR.PATCH-fix` is **merged** into `main`:
- **Version Resolution**:
  - `vX.Y.Z-rc` &rarr; `vX.Y.Z`
  - `vX.Y.Z-fix` &rarr; `vX.Y.Z-hotfix-YYYYMMDDHHMMSS`
- **Production Docker Images**: Builds and pushes multi-arch manifests (`linux/amd64`, `linux/arm64`) to Docker Hub:
  - `liberatti/nxguard:<version>`
  - `liberatti/nxguard:latest`
- **Production RPM Packages**: Compiles `el9` and `el10` RPM suites across `x86_64` and `aarch64` (`noarch` for OWASP CRS).
- **Git Tag & Release Notes**: Generates structured release notes from the matching GitHub Milestone (merged PRs, commit history, and closed issues), creates the Git tag, attaches all deduplicated `.el9` and `.el10` RPM packages to the GitHub Release, deletes the merged source branch, and closes the milestone.

### 3. Maintenance Workflows

- **`pages.yml`**: Builds and deploys the project documentation/landing site from `.github/pages` to GitHub Pages.
- **`cleanup-cache.yml`**: Scheduled weekly task (Sundays at `03:00 UTC`) that prunes GitHub Actions build caches older than 30 days.
