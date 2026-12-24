---
description: Configure NXGuard virtual hosts with Details (SANs, ports, Force SSL, TLS/mTLS, rate limits), HTTP Headers, and priority Routes via the Edit Route dialog.
---

# Services & Routing

A **Service** defines an exposed application entrypoint (virtual host) inside NGINX, combining domains, port listeners, TLS/mTLS certificates, edge limits, HTTP headers, and priority-ordered routes.

## Services List & Filters

Navigate to **Services** (`/nxg/services`) to inspect, search, enable, or disable virtual hosts.

![Services list with search, status and TLS filters, port summary, and toggle actions](/assets/snapshots/services/list.png)

### Toolbar & Table Controls

| Control / Column | Description |
|---|---|
| `Create` | Opens the wizard to register a new virtual-host Service |
| Search input | Filter by service name or domain (`Search by name or domain...`) |
| `Status` / `TLS / SSL` | Narrow services by active state or TLS configuration |
| `NAME` | Service identifier plus bound protocol/port summary (e.g. `HTTPS:443 · HTTP:80`) |
| `DOMAINS` | Primary domain and SAN chips assigned to the virtual host |
| `ROUTES` | Top route preview with remaining route count badge (e.g. `+4`) |
| `ACTIONS` | Quick enable/disable switch and row actions menu (Edit, Delete) |

---

## Editing a Service

Opening a service (`/nxg/services/edit/:id`) displays three dedicated configuration tabs: **Details**, **HTTP Headers**, and **Routes**.

### Tab 1: Details

The **Details** tab controls core NGINX limits, domains, ports, compression, and TLS/mTLS termination.

![Service Edit — Details tab showing General Information, SANs, Rate Limiting, Compression, Port Bindings, and SSL/TLS](/assets/snapshots/services/edit-details.png)

| Section | Field | Purpose |
|---|---|---|
| **General Information** | `Name` | Unique identifier for the Service (e.g. `local-dev`) |
| | `Buffer (KB)` | Proxy buffer allocation size (e.g. `1024`) |
| | `Request Body Limit (MB)` | Maximum upload/body size mapped to `client_max_body_size` |
| | `Request Timeout (seconds)` | Upstream read/send timeout before returning `504` |
| **Domains (SANs)** | `Domain name` | Add or remove virtual-host server names matched against the HTTP `Host` header |
| **Rate Limiting** | `Rate Limiting` | Allowed requests per second per client (`0` disables rate limiting) |
| **Compression** | `Add MIME Type` | Manage response MIME type chips eligible for gzip compression (`text/plain`, `application/json`, `text/css`, etc.) |
| **Port Bindings** | `PORT`, `PROTOCOL`, `FORCE SSL` | Bind listeners such as `443` (`HTTPS`) and `80` (`HTTP`), optionally redirecting plain HTTP to HTTPS |
| **SSL / TLS Configuration** | `Certificate` | Select an Internal CA, ACME, or custom PEM certificate |
| | `Require Client Certificate (mTLS)` | Enforce mutual TLS client authentication |
| | `Protocol version` | Toggle allowed TLS protocol chips (`TLSv1`, `TLSv1.1`, `TLSv1.2`, `TLSv1.3`) |

> [!TIP]
> For modern production workloads, keep only `TLSv1.2` and `TLSv1.3` active and enable **Force SSL** on your `HTTP:80` binding.

---

### Tab 2: HTTP Headers

The **HTTP Headers** tab manages headers injected into client responses and headers forwarded to backend upstreams.

![Service Edit — HTTP Headers tab with Response Headers and Upstream Request Headers](/assets/snapshots/services/edit-headers.png)

| Section | NGINX Directives | Purpose & Examples |
|---|---|---|
| **Response Headers** | `add_header` / `proxy_hide_header` | Add security headers or strip server banners returned to clients (e.g. `X-Frame-Options`, `X-Content-Type-Options`, `Referrer-Policy`, `Permissions-Policy`, `X-XSS-Protection`, hiding `X-Powered-By`) |
| **Upstream Request Headers** | `proxy_set_header` | Add or override request headers forwarded to backend services (e.g. custom tenant, routing, or correlation headers) |

Use `Create` in either section to add a new `HEADER NAME` / `HEADER VALUE` pair, then click **Save**.

---

### Tab 3: Routes

The **Routes** tab maps incoming URL regex paths to either a **redirect** or a backend **Upstream**, attaching a **Security Sensor** to each route.

![Service Edit — Routes tab showing drag-and-drop priority ordering, regex paths, destinations, and attached sensors](/assets/snapshots/services/edit-routes.png)

> [!IMPORTANT]
> Route **priority is evaluated from top to bottom**. Drag and drop rows to place specific paths (such as `^/$` or `^/(nxg/api.*)`) above catch-all routes.

| Column | Description |
|---|---|
| `PRIORITY` | Evaluation rank (`#1`, `#2`, ...) updated automatically when dragging rows |
| `NAME` | Route name and enforcement badges such as `Monitor Only` |
| `DESTINATION` | Either a redirect rule (`REDIRECT 301` URL) or target upstream pool |
| `REQUEST PATH` | Regular expression matched against the request URI (e.g. `^/$`, `^/(nxg/api.*)`) |
| `SECURITY SENSOR` | Linked [Sensor](/guide/sensors) enforcing GeoIP, RBL, and ModSecurity policies for that route |

#### Edit Route Dialog

Click **Create** or open a route's actions menu (**Edit**) to configure routing targets, URL regex matching, WAF enforcement, allowed HTTP methods, and content types in one modal:

![Edit Route dialog showing Routing Target, URL Path Matching, Security & WAF Policy, and HTTP Methods & Content](/assets/snapshots/services/dialog-edit-route.png)

| Section | Field / Control | Purpose |
|---|---|---|
| **Routing Target & Identity** | `Name` | Unique route label within the Service (e.g. `api-req`) |
| | `Type` | Route destination mode (`UPSTREAM` or redirect) |
| | `Upstream` | Target backend pool selected from [Upstreams](/guide/upstreams-certificates) (e.g. `NXGuard_API`) |
| | `Preserve Client Host` | Toggle forwarding the original `Host` header to the upstream (equivalent to Apache `ProxyPreserveHost On`) |
| **URL Path Matching** | `Request Path` | Add or remove regex pattern chips matched against the request URI (e.g. `^/(nxg/api.*)`, `^/(nxg/socket.io.*)`) |
| **Security & WAF Policy** | `Security Sensor` | Dropdown linking a reusable [Sensor](/guide/sensors) (e.g. `NXGuard_API_Sensor`) |
| | `Monitor Only` | Toggle to inspect and log security anomalies without blocking requests |
| **HTTP Methods & Content** | `Allowed HTTP Methods` | Select allowed method chips (`GET`, `HEAD`, `POST`, `OPTIONS`, `PUT`, `PATCH`, `DELETE`) |
| | `Cache Methods` | Optionally list cacheable HTTP methods |
| | `Allowed Content Types` | Restrict accepted request MIME types (`application/json`, `multipart/form-data`, `application/x-www-form-urlencoded`, `text/xml`, `application/xml`, `application/soap+xml`) |

> [!TIP]
> When rolling out a new route or tightening a sensor policy, enable **Monitor Only** first, review triggered events in [Observability & Kibana SIEM](/guide/observability-siem), and then turn blocking back on.

Click **Save** on the dialog and **Save** on the Service form so the updated virtual host is persisted and included in the next configuration apply.
