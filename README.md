<div align="center">

<img src="web/assets/logo.png" alt="NXGuard Logo" width="88">

# NXGuard

### Enterprise-Grade API Gateway, Reverse Proxy & Web Application Firewall

**Sub-millisecond traffic routing powered by NGINX & LuaJIT, real-time ModSecurity v3 + OWASP CRS protection, IP threat intelligence, and AI-assisted security operations — all in one unified platform.**

[![License](https://img.shields.io/badge/License-Apache%202.0-2563EB.svg?style=flat-square)](LICENSE)
![Docker Pulls](https://img.shields.io/docker/pulls/liberatti/nxguard?style=flat-square&logo=docker&logoColor=white&color=0EA5E9)
![Platforms](https://img.shields.io/badge/Docker-amd64%20%7C%20arm64-1E293B?style=flat-square&logo=linux&logoColor=white)
[![RPM Packages](https://img.shields.io/badge/RPM-EL9%20%7C%20EL10-10B981?style=flat-square&logo=redhat&logoColor=white)](https://github.com/liberatti/nxguard/releases)
![OWASP CRS](https://img.shields.io/badge/OWASP%20CRS-v4.25.2-7C3AED?style=flat-square&logo=owasp&logoColor=white)
[![Sponsor](https://img.shields.io/badge/Sponsor-%E2%99%A5-EA4AAA?style=flat-square&logo=github)](https://github.com/sponsors/liberatti)

[Key Capabilities](#-key-capabilities) •
[Architecture](#%EF%B8%8F-architecture) •
[Visual Tour](#-visual-tour) •
[Quick Start](#-quick-start) •
[Configuration](#%EF%B8%8F-configuration) •
[Developer Guide](README-DEV.md)

</div>

---

## ✨ Why NXGuard?

Modern APIs and web applications often force teams to stitch together separate reverse proxies, WAF engines, certificate managers, IP reputation feeds, and log shippers. **NXGuard** unifies the entire edge security stack behind a clean, bilingual (`en_US` / `pt_BR`) management console — running completely self-contained with embedded **DuckDB** or scaling horizontally with **Elasticsearch** and replica gateway nodes.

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
      <p>Built on NGINX <code>1.31.9</code> with OpenResty LuaJIT modules for dynamic routing, smart load balancing, active upstream healthchecks, rate limiting, response compression, and HTTP/HTTPS/AJP proxying.</p>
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

![NXGuard Architecture Diagram](.github/pages/src/assets/architecture_diagram.png)

- **Data Plane (`NGINX + LuaJIT + ModSecurity v3`)**: Evaluates GeoIP/RBL reputation via IPXA, enforces rate limits and WAF policies at the edge, and routes clean traffic to healthy upstream pools.
- **Control Plane (`Flask REST + Socket.IO + Angular Console`)**: Renders validated gateway configurations atomically, manages TLS lifecycles, tracks configuration history snapshots, and coordinates multi-node cluster synchronization.

---

## 📸 Visual Tour

### Security Overview Dashboard
Real-time visibility into traffic volume, blocked threats, top attacked services, geographic origin, and upstream health.

![NXGuard Dashboard](.github/pages/src/assets/dashboard.png)

### Threat Detection Log & Deep Inspection
Filter security events across structured metadata, inspect raw HTTP request/response payloads, and drill down into exact ModSecurity rule matches.

![Transactions Log](.github/pages/src/assets/transactions.png)

<table>
  <tr>
    <td width="50%" valign="top">
      <strong>Raw Request & Response Payloads</strong><br><br>
      <img src=".github/pages/src/assets/transaction-raw.png" alt="Transaction Raw Details">
    </td>
    <td width="50%" valign="top">
      <strong>Matched Rules & Trigger Evidence</strong><br><br>
      <img src=".github/pages/src/assets/transaction-rule-raw.png" alt="Transaction Rule Details">
    </td>
  </tr>
</table>

### Validated WAF Efficacy
Continuously evaluated against **GoTestWAF** attack and false-positive suites across OWASP API & Web threat categories.

![WAF Evaluation Report](.github/pages/src/assets/benchmarks.png)

### Attack Load Simulation & Latency Overhead
Tested with **100 simultaneous users** over 1m on **4 NGINX workers** (`4096M` RAM limit, `tests/locust_attack.py`, 54,664 total requests) comparing direct NGINX against NXGuard:

| Metric | Direct NGINX (No WAF) | Through NXGuard | Net Impact |
|---|---|---|---|
| **Attacks Blocked** | `0 / 8,422` (`0.0%`) | `7,263 / 8,422` (`86.2%`) | **+7,263 threats blocked** |
| **Legitimate Traffic** | `100.00%` | `100.00%` (`19,502 / 19,502`) | **Zero disruption** |
| **Median Latency (`p50`)** | `1.00 ms` | `7.00 ms` | **`+6.00 ms` WAF overhead** |
| **Throughput** | `471.08 req/s` | `471.12 req/s` | **`942.20 req/s` aggregated** |

![NXGuard Attack Load Simulation](.github/pages/src/assets/locust_attack_benchmark.svg)

* **Test Setup (`docker-compose.yml`):** NXGuard `main` (`4 NGINX workers`, `cpuset 0-3`, `4096M` RAM) compared against direct `perf-backend` (`nginx:alpine`, `2` replicas, `64M` RAM each) under mixed `30%` attack + legitimate traffic with `200` simulated client IPs (`X-Forwarded-For`) and `ipxa` (`512M` RAM) active (`Min` `0.58 ms`, `Avg` `11.29 ms`, `p95` `36.00 ms`).

---

## 🚦 Quick Start

### Option 1: Docker Compose (Recommended)

Deploy **NXGuard** alongside **IPXA** threat intelligence in under a minute:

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
      JWT_SECRET_KEY: "replace-with-a-strong-random-secret"
      TZ: "UTC"
    ulimits:
      nofile:
        soft: 65535
        hard: 65535
    tmpfs:
      - /opt/nxguard/temp:rw,noexec,nosuid,size=64m,mode=1777
      - /opt/nxguard/logs:rw,noexec,nosuid,size=128m,mode=1777
    ports:
      - "5000:5000"   # Management Console & REST API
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

## ⚙️ Configuration

Key environment variables supported by the `nxguard` service:

| Variable | Default | Description |
|:---------|:--------|:------------|
| `NXGUARD_ROLE` | `main` | Node role in the cluster (`main` for control+data plane, `replica` for data-plane nodes) |
| `NGINX_WORKER_PROCESSES` | `auto` | Number of NGINX worker processes (align with available CPU cores and container memory) |
| `JWT_SECRET_KEY` | *(auto-generated)* | Shared secret used to sign administrative JWT tokens across Gunicorn workers |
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

**Use at Your Own Risk**: You are solely responsible for any decisions made or actions taken based on the data provided by NXGuard.

---

## 📄 License

Licensed under the **Apache License 2.0**. See [LICENSE](LICENSE) for full details.

<div align="center">
  <sub>Developed with ❤️ by <strong>Gustavo Liberatti</strong></sub>
</div>
