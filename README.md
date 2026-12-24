<div align="center">

<img src="web/assets/logo.png" alt="NXGuard Logo" width="88">

# NXGuard

### Enterprise-Grade API Gateway, Reverse Proxy & Web Application Firewall

**Self-hosted, open-source WAF and ModSecurity web UI powered by NGINX ModSecurity v3, LuaJIT, OWASP CRS, IP threat intelligence, and AI-assisted security operations — all in one unified platform.**

[![Documentation](https://img.shields.io/badge/Docs-User%20Guide-0079B8.svg?style=flat-square&logo=readthedocs&logoColor=white)](https://liberatti.github.io/nxguard/)
[![License](https://img.shields.io/badge/License-Apache%202.0-2563EB.svg?style=flat-square)](LICENSE)
![Docker Pulls](https://img.shields.io/docker/pulls/liberatti/nxguard?style=flat-square&logo=docker&logoColor=white&color=0EA5E9)
![Platforms](https://img.shields.io/badge/Docker-amd64%20%7C%20arm64-1E293B?style=flat-square&logo=linux&logoColor=white)
[![RPM Packages](https://img.shields.io/badge/RPM-EL9%20%7C%20EL10-10B981?style=flat-square&logo=redhat&logoColor=white)](https://github.com/liberatti/nxguard/releases)
![OWASP CRS](https://img.shields.io/badge/OWASP%20CRS-v4.25.2-7C3AED?style=flat-square&logo=owasp&logoColor=white)
[![Sponsor](https://img.shields.io/badge/Sponsor-%E2%99%A5-EA4AAA?style=flat-square&logo=github)](https://github.com/sponsors/liberatti)

[User Guide](https://liberatti.github.io/nxguard/) •
[Key Capabilities](#-key-capabilities) •
[Architecture](#%EF%B8%8F-architecture) •
[Visual Tour](#-visual-tour) •
[Quick Start](#-quick-start) •
[Configuration](#%EF%B8%8F-configuration) •
[Developer Guide](README-DEV.md) •
[Security Policy](SECURITY.md)

</div>

---

## ✨ Why NXGuard?

Modern APIs and web applications often force teams to stitch together separate reverse proxies, WAF engines, certificate managers, IP reputation feeds, and log shippers. **NXGuard** unifies the entire self-hosted edge security stack behind a clean, bilingual (`en_US` / `pt_BR`) ModSecurity web UI and management console — running completely self-contained with embedded **DuckDB** or scaling horizontally with **Elasticsearch** and replica gateway nodes.

---

## 🚀 Key Capabilities

<table>
  <tr>
    <td width="50%" valign="top">
      <h3>🛡️ ModSecurity v3 & OWASP CRS v4</h3>
      <p>Real-time inspection against SQLi, XSS, RCE, SSRF, and protocol anomalies with per-route enforcement modes, anomaly score thresholds, trusted IP allowlists, targeted rule exclusions, and custom <code>SecRule</code> authoring.</p>
    </td>
    <td width="50%" valign="top">
      <h3>⚡ High-Performance NGINX + LuaJIT</h3>
      <p>Built on NGINX with OpenResty LuaJIT modules for dynamic routing, smart load balancing, active upstream healthchecks, rate limiting, response compression, and HTTP/HTTPS/AJP proxying.</p>
    </td>
  </tr>
  <tr>
    <td width="50%" valign="top">
      <h3>🌐 IPXA Threat Intelligence</h3>
      <p>Native integration with <strong>IPXA</strong> for low-latency GeoIP country blocking and reputation lookups across <strong>15+ Real-time Blackhole Lists (RBLs)</strong> with customizable block and bypass sensor profiles.</p>
    </td>
    <td width="50%" valign="top">
      <h3>✨ AI Security Assistant</h3>
      <p>Connect <strong>Google Gemini</strong>, <strong>Groq Cloud</strong>, or <strong>OpenAI</strong> to translate complex WAF triggers into plain-language explanations and generate ready-to-apply SecLang mitigation or false-positive exception rules.</p>
    </td>
  </tr>
  <tr>
    <td width="50%" valign="top">
      <h3>🔐 Automated PKI, TLS & mTLS</h3>
      <p>Built-in ACME / Let's Encrypt automated certificate issuance and renewal, custom external PEM certificate management, and an Internal Certification Authority (CA) for client mTLS authentication.</p>
    </td>
    <td width="50%" valign="top">
      <h3>📊 Dual-Mode Observability & Versioning</h3>
      <p>Store transaction logs locally in embedded <strong>DuckDB</strong> with zero external dependencies, or stream in real time to <strong>Elasticsearch / OpenSearch & Kibana</strong>. Every config change is versioned with <strong>RFC 8785</strong> hashes, visual diffs, and 1-click rollback.</p>
    </td>
  </tr>
</table>

---

## 🏗️ Architecture

![NXGuard Architecture Diagram](.github/pages/docs/public/assets/architecture_diagram.png)

- **Data Plane (`NGINX + LuaJIT + ModSecurity v3`)**: Evaluates GeoIP/RBL reputation via IPXA, enforces rate limits and WAF policies at the edge, and routes clean traffic to healthy upstream pools.
- **Control Plane (`Flask REST + Socket.IO + Angular Console`)**: Renders validated gateway configurations atomically, manages TLS lifecycles, tracks configuration history snapshots, and coordinates multi-node cluster synchronization.

---

## 🚦 Quick Start

### Option 1: Docker Compose (Recommended)

Deploy **NXGuard** alongside **IPXA** threat intelligence. Export a strong secret first (for example `export JWT_SECRET_KEY=$(openssl rand -hex 32)`):

```yaml
services:
  nxguard:
    image: liberatti/nxguard:latest
    restart: unless-stopped
    depends_on:
      - ipxa
    environment:
      NXGUARD_ROLE: "main"
      NGINX_WORKER_PROCESSES: "auto"
      JWT_SECRET_KEY: "${JWT_SECRET_KEY:?Set JWT_SECRET_KEY to a strong random secret}"
      TZ: "UTC"
    ulimits:
      nofile:
        soft: 65535
        hard: 65535
    tmpfs:
      - /opt/nxguard/temp:rw,noexec,nosuid,size=64m,mode=1777
      - /opt/nxguard/logs:rw,noexec,nosuid,size=128m,mode=1777
    ports:
      - "127.0.0.1:5000:5000"   # Management Console & REST API (localhost only)
      - "80:80"       # HTTP Gateway
      - "443:443"     # HTTPS Gateway
    volumes:
      - nxguard_data:/data
    deploy:
      resources:
        limits:
          memory: 2G

  ipxa:
    image: liberatti/ipxa:latest
    restart: unless-stopped
    environment:
      LOGLEVEL: "INFO"
      TZ: "UTC"
    volumes:
      - ipxa_data:/data
    deploy:
      resources:
        limits:
          memory: 512M

volumes:
  nxguard_data:
  ipxa_data:
```

```bash
docker compose up -d
```

- **Management Console:** [http://localhost:5000/nxg](http://localhost:5000/nxg)
- **Initial Credentials:** `admin@nxguard.local` / `admin`

> [!IMPORTANT]
> Always set a strong `JWT_SECRET_KEY` and change the default administrator password immediately after your first sign-in on non-local environments.

### Option 2: Native RPM Packages (Enterprise Linux 9 & 10)

Pre-built RPM packages (`nxguard-engine`, `nxguard-crs`, `nxguard-admin`, `ssdeep`, `yajl`) for **RHEL / Rocky Linux / AlmaLinux 9 (`el9`) and 10 (`el10`)** on `x86_64` and `aarch64` are published with every release on **[GitHub Releases](https://github.com/liberatti/nxguard/releases)**.

---

## 📸 Visual Tour

### Security Overview Dashboard
Real-time visibility into traffic volume, blocked threats, top attacked services, geographic origin, and upstream health.

![NXGuard Dashboard](.github/pages/docs/public/assets/dashboard.png)

### Threat Detection Log & Deep Inspection
Filter security events across structured metadata, inspect raw HTTP request/response payloads, and drill down into exact ModSecurity rule matches.

![Transactions Log](.github/pages/docs/public/assets/transactions.png)

<table>
  <tr>
    <td width="50%" valign="top">
      <strong>Raw Request & Response Payloads</strong><br><br>
      <img src=".github/pages/docs/public/assets/transaction-raw.png" alt="Transaction Raw Details">
    </td>
    <td width="50%" valign="top">
      <strong>Matched Rules & Trigger Evidence</strong><br><br>
      <img src=".github/pages/docs/public/assets/transaction-rule-raw.png" alt="Transaction Rule Details">
    </td>
  </tr>
</table>

### Validated WAF Efficacy
Evaluated with **GoTestWAF** (816 requests) against the `test-perf` route, with block status `403` and `--nonBlockedAsPassed`. NXGuard ran with **ModSecurity Paranoia Level 3**, inbound anomaly threshold `5`, and outbound threshold `5`: **71.5% overall (C-)**, **92.9% API Security (A-)**, and **50.0% Application Security (F)** (67.5% of attacks blocked, 32.6% of legitimate requests passed). The image compares these results with reference scores for other solutions. See the [benchmark guide](https://liberatti.github.io/nxguard/guide/benchmarks) to reproduce.

![WAF Evaluation Report](.github/pages/docs/public/assets/benchmarks.png)

### Attack Load Simulation & Latency Overhead
Tested with **100 simultaneous users** over 1m on **6 NGINX workers** (`4096M` RAM limit, `tests/locust_attack.py`, 52,210 total requests) comparing direct NGINX against NXGuard:

| Metric | Direct NGINX (No WAF) | Through NXGuard | Net Impact |
|---|---|---|---|
| **Attacks Blocked** | `0 / 8,021` (`0.0%`) | `7,617 / 8,024` (`94.9%`) | **+7,617 threats blocked** |
| **Legitimate Traffic** | `100.00%` | `80.62%` (`15,055 / 18,673`) | **3,618 errors** |
| **Median Latency (`p50`)** | `1.00 ms` | `13.00 ms` | **`+12.00 ms` WAF overhead** |
| **Throughput** | `449.12 req/s` | `449.40 req/s` | **`898.52 req/s` aggregated** |

![NXGuard Attack Load Simulation](.github/pages/docs/public/assets/locust_attack_benchmark.svg)

* **Test Setup (`docker-compose.yml`):** NXGuard `main` (`6 NGINX workers`, `cpuset 0-3`, `4096M` RAM) compared against direct `test-perf` (`nginx:alpine`, `2` replicas, `64M` RAM each) under mixed `30%` attack + legitimate traffic with `200` simulated client IPs (`X-Forwarded-For`) and `ipxa` (`512M` RAM) active (`Min` `0.61 ms`, `Avg` `20.02 ms`, `p95` `58.00 ms`).

---

## ⚙️ Configuration

Key environment variables supported by the `nxguard` service:

| Variable | Default | Description |
|:---------|:--------|:------------|
| `NXGUARD_ROLE` | `main` | Node role in the cluster (`main` for control+data plane, `replica` for data-plane nodes) |
| `NGINX_WORKER_PROCESSES` | `auto` | Number of NGINX worker processes (align with available CPU cores and container memory) |
| `JWT_SECRET_KEY` | *(auto-generated)* | Secret used to sign administrative JWT tokens. Set it explicitly so all Gunicorn workers and nodes share the same value and sessions survive restarts |
| `APP_CONTEXT` | `/nxg` | Base URL path where the management UI and `/api` endpoints are served |
| `NXGUARD_ENDPOINT` | `http://localhost:5000/nxg` | Control-plane URL used by replica nodes to pull active configuration |
| `NXGUARD_API_KEY` | *(auto-generated)* | Shared cluster token for node communication |
| `CERTIFICATE_RENEW` | `7` | Days before expiration to trigger automatic ACME certificate renewal |
| `LOGLEVEL` | `INFO` | Application logging verbosity (`DEBUG`, `INFO`, `WARNING`, `ERROR`) |

---

## 🔢 WAF Rule ID Ranges

| Range                     | Description                |
|:--------------------------|:---------------------------|
| **1-9,999**               | Local/internal use (ModSecurity core checks `50-55`) |
| **10,000-10,999**         | NXGuard engine control rules (`10000` route mode, `10101+` trusted IPs, `10201+` exclusions) |
| **11,000-11,999**         | NXGuard custom rules (user-defined, 1,000 contiguous IDs) |
| **100,000-199,999**       | Oracle published rules |
| **200,000-299,999**       | Comodo published rules |
| **300,000-399,999**       | GotRoot.com rules |
| **900,000-999,999**       | OWASP Core Rule Set (CRS) |
| **2,000,000-2,999,999**   | Trustwave SpiderLabs rules |

### Rule Category ID Ranges

| Range                     | Description                |
|:--------------------------|:---------------------------|
| **1-899**                 | NXGuard custom categories (user-defined) |
| **900-999**               | OWASP Core Rule Set (CRS) categories |

---

## 🛠️ Contributing & Developer Documentation

Looking to build NXGuard from source, compile EL9/EL10 RPM packages, run GoTestWAF security benchmarks, or understand the CI/CD release pipeline?

👉 Read the **[Developer & Maintainer Guide (README-DEV.md)](README-DEV.md)**.

---

## ⚖️ Limitation of Liability

**Disclaimer of Warranty**: This software is provided "AS IS", without warranty of any kind, express or implied. The author(s) and contributor(s) shall not be liable for any claim, damages, or other liability, whether in an action of contract, tort, or otherwise, arising from, out of, or in connection with the software or the use or other dealings in the software.

**Use at Your Own Risk**: NXGuard reduces exposure but does not replace secure application code or guarantee protection against all attacks. You are solely responsible for decisions made or actions taken based on the data it provides.

---

## 📄 License

Licensed under the **Apache License 2.0**. See [LICENSE](LICENSE) for full details.

<div align="center">
  <sub>Developed with ❤️ by <strong>Gustavo Liberatti</strong></sub>
</div>
