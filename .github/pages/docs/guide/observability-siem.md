---
description: Security Insights, Threat Detection Details (AI Analysis, Raw JSON), 3 Kibana dashboards, server_id cross-filtering, and transaction log schema.
---

# Observability & Kibana SIEM

NXGuard supports two telemetry backends that can be selected in **Settings > Logs & Retention**:

- **DuckDB (Embedded)**: Zero external dependencies; ideal for single-node deployments and fast local SQL aggregations.
- **Elasticsearch & Kibana**: Real-time multi-node streaming across `main` and `worker` gateways with pre-built dashboards and Discover support.

## Security Insights

The **Security Insights** view (`/nxg/security-insights`) visualizes request throughput, blocked threats, IPXA cache hit rates, non-upstream latency, inspection categories, and WAF enforcement actions. Use the time-range selector alongside the `sensor`, `route`, and `service` filters to narrow metrics interactively.

![Security Insights console view with live traffic, latency, and inspection analytics](/assets/snapshots/observability/security-insights.png)

## Threat Detection Log

The **Threat Detection Log** (`/nxg/threat-detection`) provides a searchable transaction stream for incident triage. Operators can filter by service, HTTP status, client IP, country, anomaly score, and triggered ModSecurity rule IDs, then refresh or export results as JSON directly from the title toolbar.

![Threat Detection Log view with multi-criteria filters and export controls](/assets/snapshots/observability/threat-detection.png)

### Threat Detection Details Dialog

Click any transaction row to open **Threat Detection Details**. The dialog header displays the transaction `ID` and quick status badges (method, HTTP status, action, and blocking layer such as `GET`, `403`, `blocked`, `waf`), organized across four tabs: **`Overview`**, **`AI Analysis`**, **`HTTP & Payload`**, and **`Raw JSON`**.

#### Overview Tab

Summarizes request metadata, routing context, gateway node, anomaly score, block reason, and matched ModSecurity rules:

![Threat Detection Details — Overview tab with request metadata, server ID, block reason, and matched WAF rules](/assets/snapshots/observability/dialog-threat-overview.png)

| Field | Description |
|---|---|
| `REQUEST` | HTTP method and full target URI (e.g. `GET /test-perf?file=..%2F..%2Fetc%2Fpasswd`) |
| `CLIENT IP` / `DESTINATION` | Source client address:port and matched gateway listener |
| `HTTP / DURATION` | Negotiated HTTP version and total transaction duration |
| `SERVER ID` | Gateway node ID (`main` or `worker`) that handled the request |
| `ROUTE / SERVICE` / `TIMESTAMP` | Matched service/route context and log timestamp |
| `ANOMALY SCORE` / `BLOCK REASON` | Computed anomaly score and reason the request was blocked |
| `Matched WAF Rules` | List of triggered ModSecurity rules (or empty notice if blocked by NGINX/mTLS/IPXA) |

#### AI Analysis Tab

Provides one-click AI incident triage directly on the selected transaction using the configured LLM provider (badge shows provider and model, e.g. `gemini · gemini-flash-lite-latest`):

![Threat Detection Details — AI Analysis tab showing Explain Log, Suggest Block/Allow Rule buttons, and Log Explanation](/assets/snapshots/observability/dialog-threat-ai.png)

- **`Explain Log`**: Produces a plain-language **Log Explanation** describing what the request attempted and why it was blocked.
- **`Suggest Block Rule`**: Generates a custom `SecRule` designed to block similar attack patterns with logging and audit enabled.
- **`Suggest Allow Rule`** (`Recommended` badge when appropriate): Drafts a targeted false-positive exception rule to safely allow legitimate traffic.

#### Raw JSON Tab

Displays the complete pretty-printed transaction record (`_id`, `action`, `blocked_by`, `destination`, `geoip`, `http`, `ipxa`, `logtime`, `mtls`, `rate_limit`, `reputation`, `route_name`, `score`, `sensor`, `server_id`, `service`, `source`, `unique_id`, `upstream`, `user_agent`) with a **`Copy JSON`** button for incident tickets or SIEM correlation:

![Threat Detection Details — Raw JSON tab with full transaction payload and Copy JSON button](/assets/snapshots/observability/dialog-threat-raw-json.png)

---

## Elasticsearch & Kibana One-Click Setup

1. Open **Settings** (`/nxg/settings`) and switch logging to **Elasticsearch / OpenSearch**.
2. In **Elasticsearch Cluster Connection**, fill in `Elasticsearch URL`, username, and password, then click **Connect & Setup**:
   - Verifies connectivity and authentication (`/_cluster/health`).
   - Creates/updates the composable index template (`nxguard_trn_template`) and daily index (`nxguard_trn-YYYY.MM.DD`).
   - Provisions the `nxguard_trn*` Data View for immediate exploration in Kibana **Discover** when `Dashboards URL` is set.
3. In **Dashboards & Analytics (Kibana / OpenSearch)**, enter `Dashboards URL` and credentials, then click **Connect & Setup** to import all three self-contained `.ndjson` dashboards from `engine/elasticsearch/dashboards/`.

> [!NOTE]
> The **Connect & Setup** buttons stay enabled at all times so you can safely re-verify connectivity or re-import updated dashboard templates after an upgrade.

## Included Kibana Dashboards

| File | Dashboard Name | Panels | Highlights |
|---|---|---|---|
| `security_insights.ndjson` | **NxGuard - Security Insights** | 20 | Traffic KPIs, non-upstream latency, IPXA cache hits, **Top Triggered Rules** with `audit.messages.message.keyword`, and `server_id` node balancing |
| `threat_detection_log.ndjson` | **NxGuard - Threat Detection Log** | 9 | Searchable transaction stream (`nxguard_threat_detection_search`), `server_id` pie & column, severity and action filters |
| `web_traffic_analytics.ndjson` | **NxGuard - Web Traffic Analytics** | 17 | AWStats-style traffic analytics: unique visitors, bandwidth, HTTP status codes, top URLs, referrers, browsers, GeoIP, and `server_id` balancing |

## Multi-Node Cross-Filtering (`server_id`)

Every gateway node stamps its correlated access and ModSecurity audit documents with its own `server_id` (`keyword` field). Clicking a node slice or row in the `server_id` chart filters all other visualizations on the dashboard to isolate load balancing or node-specific anomalies.

---

## Transaction Log Schema Reference

Complete list of fields indexed in `nxguard_trn-*` (and exported in **Raw JSON**), matching `engine/elasticsearch/index_mappings.json`:

### 1. Core Identity, Node & Verdict

| Field | Type | Description |
|---|---|---|
| `logtime` | `date` | Correlated transaction timestamp (ISO-8601 / epoch millis) |
| `unique_id` | `keyword` | Unique correlation ID tying access and WAF audit records |
| `server_id` | `keyword` | Gateway node identifier (`main` / `worker`) for balancing & cross-filtering |
| `action` | `keyword` | Final transaction verdict (`allowed`, `blocked`, etc.; includes `.keyword`) |
| `blocked_by` | `keyword` | Layer responsible for blocking (`waf`, `geoip`, `rbl`, `rate_limit`, `mtls`, etc.) |
| `score` | `integer` | Overall computed anomaly score |
| `limit_req_status` | `keyword` | NGINX rate-limit evaluation status |
| `geoip_status` | `keyword` | GeoIP pre-flight check status |
| `rbl_status` | `keyword` | RBL reputation check status |
| `ipxa` | `keyword` | IPXA lookup status/outcome |

### 2. Routing, Service, Sensor & Upstream

| Field | Type | Description |
|---|---|---|
| `route_name` | `keyword` | Matched route name (includes `.keyword`) |
| `route._id` / `route.name` | `keyword` | Route identifier and name (`.name` includes `.keyword`) |
| `service._id` / `service.name` | `keyword` | Virtual-host Service identifier and name (`.name` includes `.keyword`) |
| `sensor._id` / `sensor.name` | `keyword` | Security Sensor identifier and name (`.name` includes `.keyword`) |
| `sensor.action` / `sensor.blocked_by` | `keyword` | Sensor-level decision and blocking source |
| `upstream._id` / `upstream.name` | `keyword` | Target Upstream pool identifier and name (`.name` includes `.keyword`) |
| `upstream.target` / `upstream.status` | `keyword` | Selected backend endpoint (`host:port`) and upstream status |

### 3. Network, Client & User-Agent

| Field | Type | Description |
|---|---|---|
| `source.ip` | `ip` | Client source IP address |
| `source.port` | `integer` | Client ephemeral source port |
| `source.geo.ip` | `ip` | IP evaluated for GeoIP resolution |
| `source.geo.country` | `keyword` | Resolved country code/name (includes `.keyword`) |
| `destination.ip` | `ip` | Gateway destination IP address |
| `destination.port` | `integer` | Gateway listening port (`80`, `443`, etc.) |
| `destination.host` | `keyword` | Requested HTTP `Host` header (includes `.keyword`) |
| `user_agent.family` | `keyword` | Parsed browser/client family (includes `.keyword`) |
| `user_agent.major` / `user_agent.minor` | `integer` | Parsed client major and minor version numbers |

### 4. Edge Security Layers (Rate Limit, GeoIP, Reputation & mTLS)

| Field | Type | Description |
|---|---|---|
| `rate_limit.action` / `rate_limit.zone` | `keyword` | Rate-limiting action taken and matched NGINX zone |
| `geoip.action` / `geoip.country_code` | `keyword` | GeoIP enforcement action and ISO country code |
| `reputation.action` | `keyword` | IPXA RBL reputation action |
| `reputation.trusted` | `boolean` | `true` when client IP matched a **Trusted Feed** profile |
| `reputation.reasons` | `keyword` | Matched RBL/threat feed names (includes `.keyword`) |
| `reputation.score` | `integer` | IPXA risk score |
| `mtls.enabled` / `mtls.verified` | `boolean` | Whether client mTLS is enabled and verification succeeded |
| `mtls.fingerprint` | `keyword` | Client certificate fingerprint |
| `mtls.subject_dn` / `mtls.issuer_dn` | `keyword` | Client certificate Subject DN and Issuer DN |

### 5. HTTP Transaction (`http.*`)

| Field | Type | Description |
|---|---|---|
| `http.version` | `keyword` | HTTP protocol version (`1.1`, `2.0`, etc.) |
| `http.duration` | `float` | Total request processing duration (seconds) |
| `http.uht` / `http.urt` | `float` | Upstream header time (`uht`) and upstream response time (`urt`) |
| `http.referer` | `keyword` | HTTP `Referer` header (includes `.keyword`) |
| `http.request_line` | `text` | Full raw HTTP request line |
| `http.request.method` | `keyword` | HTTP method (`GET`, `POST`, etc.; includes `.keyword`) |
| `http.request.uri` | `keyword` | Request URI including query string (includes `.keyword`) |
| `http.request.bytes` | `long` | Incoming request size in bytes |
| `http.request.body` | `text` | Captured request body payload (when logged by audit) |
| `http.request.headers` | `nested` | Request header pairs (`name`: `keyword`, `value`: `keyword`) |
| `http.request.files` | `nested` | Uploaded files metadata (`name`: `keyword`, `size`: `long`, `filename`: `keyword`) |
| `http.response.status_code` | `integer` | Returned HTTP status code (`200`, `403`, `502`, etc.) |
| `http.response.bytes` | `long` | Outgoing response size in bytes |
| `http.response.body` | `text` | Captured response body payload (when logged by audit) |
| `http.response.headers` | `nested` | Response header pairs (`name`: `keyword`, `value`: `keyword`) |

### 6. ModSecurity WAF Audit (`audit.*`)

| Field | Type | Description |
|---|---|---|
| `audit.engine` / `audit.connector` / `audit.mode` | `keyword` | ModSecurity engine version, connector, and mode |
| `audit.components` / `audit.rulesets` | `keyword` | Loaded engine components and ruleset identifiers |
| `audit.is_interrupted` | `boolean` | `true` when ModSecurity interrupted the transaction |
| `audit.handler` / `audit.server` | `keyword` | Handler name and server banner recorded by ModSecurity |
| `audit.matched_rules` | `keyword` | Array of triggered rule IDs |
| `audit.error_messages` | `text` | Raw ModSecurity error log lines |
| `audit.files` | `nested` | Audited upload entries (`name`: `keyword`, `size`: `long`, `filename`: `keyword`) |
| `audit.stopwatch` | `object` | Phase timing metrics (`p1`, `p2`, `p3`, `p4`, `p5`, `sr`, `sw`, `l`, `gc` — all `long`) |
| `audit.messages.rule_code` / `audit.messages.ruleId` | `keyword` | Triggered rule code / ID |
| `audit.messages.message` | `text` | Human-readable rule message (includes `.keyword`, `ignore_above: 512`) |
| `audit.messages.text` | `text` | Full formatted rule message entry |
| `audit.messages.severity` | `keyword` | Rule severity (`CRITICAL`, `WARNING`, `NOTICE`, etc.) |
| `audit.messages.data` / `audit.messages.match` | `text` | Matched payload excerpt (`logdata`) and match expression |
| `audit.messages.reference` | `text` | External rule reference details |
| `audit.messages.file` / `audit.messages.lineNumber` | `keyword` | Source `.conf` file path and line number |
| `audit.messages.tags` | `keyword` | CRS and custom rule tags |
| `audit.messages.ver` / `rev` / `maturity` / `accuracy` | `keyword` | Rule version, revision, maturity, and accuracy metadata |
