# 🛠️ NXGuard Developer Guide

Internal architecture, local development, builds and packaging, WAF benchmarking, and the CI/CD release process.

For the product overview and quick deployment, see [README.md](README.md).

---

## 📂 Repository Structure

```text
nxguard/
├── api/                    # Flask REST API, Socket.IO and DuckDB persistence
│   ├── controller/         # HTTP endpoints, validation, authentication
│   ├── middleware/         # Auth decorators, DuckDB DAO, shared utilities
│   ├── model/              # Marshmallow schemas, DTOs, enums
│   ├── repository/         # DuckDB queries and schema creation
│   ├── services/           # Business logic, config audit, AI and external integrations
│   └── tools/              # Operational tasks (ACME, log ingestion, cluster sync)
├── engine/                 # Gateway configuration generator and Lua runtime
│   ├── elasticsearch/      # Elasticsearch index templates and mappings
│   ├── lua/nxguard/        # LuaJIT modules (WAF, GeoIP/RBL via IPXA, healthchecks, metrics)
│   ├── templates/          # Jinja2 templates for NGINX and ModSecurity
│   └── render.py           # Configuration rendering coordinator
├── packaging/rpm/          # RPM specs (nxguard-engine, -admin, -crs, ssdeep, yajl)
├── web/                    # Angular 22 console (Angular Material, RxJS, ngx-translate)
│   ├── app/                # Components, services, guards, interceptors
│   └── assets/i18n/        # Translations (en_US.json, pt_BR.json)
├── .github/workflows/      # CI/CD pipelines
├── Dockerfile              # Multi-stage build (engine, frontend, admin, rpms, runtime)
├── docker-compose.yml      # Local stack (NXGuard, IPXA, test backends)
├── cli.py                  # CLI entrypoints and container healthchecks
├── config.py               # Environment and runtime configuration
└── main.py                 # Application bootstrap
```

### Architectural Boundaries

- **Backend (`api/`)**: Dependencies flow downward: `controller` → `services` / `tools` → `repository` → `model`. SQL stays in `api/repository/` through `DuckDAO`, and schemas in `api/model/` do no I/O.
- **Gateway (`engine/`)**: `engine/templates/` and `engine/lua/nxguard/` are the source of truth. `engine/render.py` generates the runtime files from the active configuration.
- **Frontend (`web/`)**: Angular standalone components with Angular Material. Keep `en_US.json` and `pt_BR.json` in sync whenever a label changes.

---

## 💻 Local Development

### 1. Local Stack

`docker-compose.yml` starts NXGuard (`main`), IPXA, and three test backends:

```bash
docker compose up -d --build
```

| Service | Endpoint | Notes |
|:--------|:---------|:------|
| `main` (console and API) | `http://localhost:5000/nxg` | Default login: `admin@nxguard.local` / `admin` |
| `main` (gateway) | `http://localhost`, `https://localhost` | Ports `80` and `443` |
| `ipxa` | `http://localhost:5001` | IP reputation and GeoIP |
| `test-perf` | `http://localhost:8081`, `:8082` | 2× `nginx:alpine` |
| `test-ajp` | `http://localhost:8089`, `ajp://localhost:8009` | Tomcat 9 (AJP/1.3) |
| `test-fastcgi` | `fastcgi://localhost:9000` | PHP-FPM 8.3 |

#### Test Routes

The routes `/test-perf`, `/test-ajp/`, and `/test-fastcgi/` belong to the `local-dev` service in `data/init-data.json`. Each is reachable through the gateway at `http://localhost/<route>`:

```bash
curl -i http://localhost/test-perf
curl -i http://localhost/test-ajp/          # JSON diagnostics + JSESSIONID cookie
curl -i http://localhost/test-fastcgi/      # JSON diagnostics + PHPSESSID cookie
```

> [!TIP]
> To test backend or Lua changes without rebuilding the image, uncomment the volume mounts under `services.api.volumes` in `docker-compose.yml`.

### 2. Frontend (`web/`)

Requires Node.js 22+:

```bash
cd web
npm install --legacy-peer-deps
npm run build     # production build
npm start         # development server with live reload
```

### 3. Backend Linting

Requires Python 3.12+:

```bash
pip install flake8 -r requirements.txt
flake8 . --exclude=web --count --select=E9,F63,F7,F82 --show-source --statistics
flake8 . --exclude=web --count --exit-zero --max-complexity=50 --max-line-length=256 --statistics
```

### 4. DuckDB Schema Migrations

Each repository (`api/repository/*_repository.py`) applies versioned, per-table migrations through `DuckDAO` (`api/middleware/repository/duck_db.py`):

- **Tracking:** The `_schema_migrations` table in each database file (`app.duckdb`, `log.duckdb`) stores `(table_name, version, updated_at)`.
- **Execution:** Each DAO calls `ensure_migrations()` on startup. It runs under the per-file write lock, applies only steps newer than the stored version, and runs once per process.
- **Baseline (`v1`):** Uses `CREATE TABLE IF NOT EXISTS`, `ADD COLUMN IF NOT EXISTS`, and `create_index(...)`, so fresh and legacy databases converge on the same schema.

#### Adding a Migration

1. **Never edit a released version.** Add a new `_migrate_vN()` method instead of changing `_migrate_v1()`.
2. **Register it** in `get_migrations()` in ascending order:

   ```python
   class ExampleDao(DuckDAO):
       def __init__(self):
           super().__init__(db_path=config.DB_PATH, table_name="example", schema=ExampleSchema)
           self.ensure_migrations()

       def get_migrations(self):
           return [
               (1, self._migrate_v1),
               (2, self._migrate_v2),
           ]

       def create_schema(self):
           self.ensure_migrations()

       def _migrate_v2(self):
           self.ddl(f"ALTER TABLE {self.table_name} ADD COLUMN IF NOT EXISTS notes TEXT;")
           self.create_index("idx_example_notes", ["notes"])
   ```

3. **Update the model.** Change the Marshmallow schema in `api/model/` and any column allowlists (for example `ROUTE_COLS`, `CERTIFICATE_COLUMNS`) or `from_dict` / `to_dict` conversions in the DAO.
4. **Keep fresh installs correct.** Add the new column to the `CREATE TABLE IF NOT EXISTS` in `_migrate_v1()` only if that is safe, and keep the `ALTER TABLE` in the new migration so existing databases upgrade.
5. **Test on a temporary database**, never on `data/*.duckdb`: once from scratch and once from a database at the previous version.

---

## 📦 Docker and RPM Packaging

The `Dockerfile` has these stages:

1. **`build_engine`**: Builds yajl, ssdeep, OWASP CRS, Lua 5.1, LuaJIT, ModSecurity v3, and NGINX (with the OpenResty Lua, AJP, and ModSecurity modules) into RPMs. Check the `Dockerfile` for exact versions.
2. **`build_frontend`**: Builds the Angular production bundle (`web/dist`).
3. **`build_admin`**: Packages the Flask backend, Python 3.12 dependencies, Lua scripts, and the frontend into `nxguard-admin`.
4. **`rpms`**: Scratch stage that exports every RPM from the previous stages.
5. **`main`**: Rocky Linux runtime image with the RPMs installed under `/opt/nxguard`.

### Build the Runtime Image

```bash
docker buildx build --target main -t liberatti/nxguard:dev .
```

### Export RPMs (EL9 and EL10)

Set `EL_VERSION` to `9` or `10`:

```bash
EL_VERSION=10
docker buildx build \
  --target rpms \
  --build-arg EL_VERSION=$EL_VERSION \
  --build-arg RPM_DIST=.el$EL_VERSION \
  --build-arg RPM_VERSION=1.0.9 \
  --build-arg RPM_RELEASE=1 \
  --output type=local,dest=./dist/rpms/el$EL_VERSION \
  .
```

---

## 🧪 WAF Validation

> [!NOTE]
> When changing engine templates or custom rule validators, follow the reserved rule and category ID ranges in [README.md](README.md#-waf-rule-id-ranges) to avoid collisions.

### GoTestWAF

Measures detection and false-positive rates against a running gateway:

```bash
docker run --rm --shm-size=2g --add-host localhost:host-gateway \
  -v "${PWD}:/app/reports" wallarm/gotestwaf \
  --addDebugHeader --url=http://localhost/test-perf/ \
  --blockStatusCodes=403 --reportFormat=html --noEmailReport --nonBlockedAsPassed
```

Add `--testSet=false-pos` to run only the false-positive suite. The reference baseline uses this inspection profile:

```yaml
inspection:
  score:
    inbound: 5
    outbound: 5
  level: 3
```

### Attack Load Simulation (Locust)

`tests/locust_attack.py` sends mixed legitimate and attack traffic to the direct `test-perf` backends and to NXGuard, then compares latency, blocked attacks, and false positives.

```bash
pip install locust

# 100 users, 40/s ramp-up, 10 minutes
nice -n 10 taskset -c 4-5 locust -f tests/locust_attack.py \
  --processes 2 --headless -u 100 -r 40 -t 10m --reset-stats --only-summary
```

> [!TIP]
> **CPU isolation:** `docker-compose.yml` pins `main` to `cpuset: "0-3"` and keeps temp and log directories on `tmpfs`. Running Locust with `taskset -c 4-5` and `nice -n 10` keeps it from competing with the NGINX workers. `--processes 2` avoids saturating a single Python `gevent` loop, and `-u 100` keeps the load below CPU saturation. Adjust the core ranges to your `nproc`.

On exit, Locust prints a Direct vs NXGuard comparison (Min, Avg, p50, p95, p99, Max, blocked attacks, and legitimate pass rate). With `NXG_UPDATE_DOCS=1`, it also refreshes the benchmark section of `README.md`, `.github/pages/docs/public/assets/locust_attack_benchmark.svg`, and the results tables in `.github/pages/docs/{,pt/}guide/benchmarks.md`.

| Variable | Default | Description |
|---|---|---|
| `NXG_DIRECT_URL` | `http://localhost:8081/test-perf,http://localhost:8082/test-perf` | Direct backend URL(s), comma-separated |
| `NXG_GATEWAY_URL` | `http://localhost/test-perf` | NXGuard URL (`NXG_ATTACK_URL` is a legacy alias) |
| `NXG_ATTACK_RATIO` | `0.30` | Share of requests carrying attack payloads (`0.0`–`1.0`) |
| `NXG_BLOCK_CODES` | `403` | Status codes counted as blocked |
| `NXG_WAIT_MIN` / `NXG_WAIT_MAX` | `0.10` / `0.30` | Wait between requests, in seconds |
| `NXG_IP_POOL_SIZE` | `200` | Simulated client IPs via `X-Forwarded-For` (`0` disables) |
| `NXG_GOTESTWAF_DIR` | *(empty)* | Extra GoTestWAF `.yml` / `.yaml` testcases to include |
| `NXG_TARGET_PROFILES` | `test-perf,test-ajp,test-fastcgi` | Routes to test, comma-separated |
| `NXG_UPDATE_DOCS` | `1` | Update the benchmark docs on exit (`0` disables) |
| `NXG_BENCH_WORKERS` / `NXG_BENCH_MEMORY` | from `docker-compose.yml` | Override the worker count and memory limit recorded in the docs |

---

## 🔄 Release and CI/CD

GitHub Actions workflows in `.github/workflows/` automate the release cycle:

```mermaid
flowchart LR
    A["Push to v1.0.x-rc / v*-fix"] --> B["CI / develop"]
    B --> C["Docker Hub: v1.0.x-rc"]
    B --> K["RPM artifacts: el9 and el10"]
    C --> D["Pull request to main"]
    D --> E["PR merged"]
    E --> F["CI / main"]
    F --> G["Docker Hub: v1.0.x and latest"]
    F --> H["Git tag: v1.0.x"]
    F --> I["Delete source branch"]
    F --> J["GitHub Release and close milestone"]
```

### Release Candidates and Hotfixes (`develop-flow.yml`)

Runs on `push` or `pull_request` for `v*-rc` and `v*-fix` branches (for example `v1.0.9-rc`):

- **Lint:** `flake8` on Python 3.12.
- **Docker:** Multi-arch build (`linux/amd64`, `linux/arm64`).
- **RPMs:** EL9 and EL10 on `x86_64` and `aarch64`, uploaded as workflow artifacts.
- **Pre-release tag:** On `push`, publishes the image under the branch name without touching `latest`:

  ```bash
  docker pull liberatti/nxguard:v1.0.9-rc
  ```

### Production Release (`release-flow.yml`)

Runs when a pull request from a `vX.Y.Z-rc` or `vX.Y.Z-fix` branch is merged into `main`:

- **Version:** `vX.Y.Z-rc` → `vX.Y.Z`; `vX.Y.Z-fix` → `vX.Y.Z-hotfix-YYYYMMDDHHMMSS`.
- **Docker:** Pushes the multi-arch image as `liberatti/nxguard:<version>` and `latest`.
- **RPMs:** Builds the EL9 and EL10 packages (`noarch` for OWASP CRS).
- **Release:** Generates release notes from the matching GitHub milestone, creates the Git tag, attaches the RPMs to the release, deletes the source branch, and closes the milestone.

### Maintenance Workflows

- **`pages.yml`**: Builds and deploys the documentation site from `.github/pages`.
- **`cleanup-cache.yml`**: Deletes GitHub Actions caches older than 30 days every Sunday at 03:00 UTC.
