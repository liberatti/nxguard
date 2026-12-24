---
layout: home
title: NXGuard — API Gateway & Web Application Firewall
titleTemplate: false
description: Self-hosted, open-source NGINX ModSecurity v3 WAF, ModSecurity web UI, and API Gateway with OWASP CRS, IPXA GeoIP/RBL, and Kibana SIEM.

hero:
  name: NXGuard
  text: Enterprise API Gateway & Web Application Firewall
  tagline: Self-hosted, open-source NGINX ModSecurity v3 WAF and ModSecurity web UI with LuaJIT, OWASP CRS 4.25+, IPXA threat intelligence, and DuckDB / Kibana SIEM.
  image:
    src: /assets/snapshots/observability/security-insights.png
    alt: NXGuard Security Insights
  actions:
    - theme: brand
      text: Get Started
      link: /guide/getting-started
    - theme: alt
      text: View on GitHub
      link: https://github.com/liberatti/nxguard

features:
  - icon: '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M12 22s8-4 8-10V5l-8-3-8 3v7c0 6 8 10 8 10z"/></svg>'
    title: ModSecurity v3 & OWASP CRS
    details: Native ModSecurity v3.0.14 with OWASP CRS 4.25+ defending against SQLi, XSS, RCE, SSRF, LFI/RFI, and protocol evasions.
    link: /guide/rule-categories
  - icon: '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><polygon points="13 2 3 14 12 14 11 22 21 10 12 10 13 2"/></svg>'
    title: NGINX 1.31 & LuaJIT Core
    details: High-concurrency gateway with OpenResty LuaJIT modules for GeoIP/RBL pre-flight, rate limiting, and HTTP/HTTPS/AJP proxying.
    link: /guide/services
  - icon: '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="12" r="10"/><line x1="2" y1="12" x2="22" y2="12"/><path d="M12 2a15.3 15.3 0 0 1 4 10 15.3 15.3 0 0 1-4 10 15.3 15.3 0 0 1-4-10 15.3 15.3 0 0 1 4-10z"/></svg>'
    title: IPXA Threat Intelligence
    details: Live IP reputation lookups, country-level GeoIP blocking, and 21 categorized RBL feeds with granular trusted feed profiles.
    link: https://liberatti.github.io/ipxa/
    linkText: Visit IPXA
  - icon: '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><polyline points="23 4 23 10 17 10"/><polyline points="1 20 1 14 7 14"/><path d="M3.51 9a9 9 0 0 1 14.85-3.36L23 10M1 14l4.64 4.36A9 9 0 0 0 20.49 15"/></svg>'
    title: Multi-Node Cluster & SCN Sync
    details: Scale horizontally with main and worker nodes synchronized via lightweight SCN polling and live integration healthchecks.
    link: /guide/cluster-overview
  - icon: '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><line x1="18" y1="20" x2="18" y2="10"/><line x1="12" y1="20" x2="12" y2="4"/><line x1="6" y1="20" x2="6" y2="14"/></svg>'
    title: DuckDB & Elasticsearch SIEM
    details: Zero-dependency local SQL analytics or real-time streaming to Elasticsearch with 3 pre-built Kibana dashboards and server_id filtering.
    link: /guide/observability-siem
  - icon: '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><rect x="3" y="11" width="18" height="11" rx="2" ry="2"/><path d="M7 11V7a5 5 0 0 1 10 0v4"/></svg>'
    title: Audit History & 1-Click Rollback
    details: Every configuration revision creates an immutable RFC 8785 hashed snapshot with visual DeepDiff comparison and instant restore.
    link: /guide/settings-audit
---

## Quick Start

Deploy NXGuard together with IPXA in seconds using **Docker Compose**, or install native **Enterprise Linux RPM** packages on Rocky, Alma, or RHEL 9/10.

::: code-group

```yaml [docker-compose.yml]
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
      - "5000:5000"   # Management Console & API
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

```bash [Start Stack]
# Start NXGuard + IPXA in the background
docker compose up -d

# Check container status
docker compose ps

# Verify Management Console health
curl -I http://localhost:5000/nxg
```

```bash [RPM (EL9 / EL10)]
# Download nxguard-engine, nxguard-crs, and nxguard-admin from:
# https://github.com/liberatti/nxguard/releases
sudo dnf install ./nxguard-engine-*.rpm ./nxguard-crs-*.rpm ./nxguard-admin-*.rpm

# Enable and start the gateway services
sudo systemctl enable --now nxguard-admin nxguard
```

:::

> [!WARNING]
> Always replace `JWT_SECRET_KEY` with a strong random secret before exposing NXGuard outside localhost. In multi-node clusters, every worker and `main` node must share the exact same `JWT_SECRET_KEY`.

## Console Access

<div class="nxg-access-grid">
<div class="nxg-access-card">
<div class="nxg-card-title">Management Console &amp; Credentials</div>
<div class="nxg-card-sub">Default endpoints and initial administrator login</div>
<div class="nxg-kv-list">
<div class="nxg-kv-row">
<span class="nxg-kv-label">Console URL</span>
<code class="nxg-kv-code">http://localhost:5000/nxg</code>
</div>
<div class="nxg-kv-row">
<span class="nxg-kv-label">Administrator</span>
<code class="nxg-kv-code">admin@nxguard.local</code>
</div>
<div class="nxg-kv-row">
<span class="nxg-kv-label">Initial Password</span>
<code class="nxg-kv-code">admin</code>
</div>
<div class="nxg-kv-row">
<span class="nxg-kv-label">Gateway Ports</span>
<code class="nxg-kv-code">80 (HTTP) / 443 (HTTPS)</code>
</div>
</div>
</div>

<div class="nxg-access-card">
<div class="nxg-card-title">Supported Distributions &amp; Next Steps</div>
<div class="nxg-card-sub">Multi-arch containers and native Enterprise Linux packages</div>
<div class="nxg-pills">
<span class="nxg-pill">Docker: linux/amd64 &amp; arm64</span>
<span class="nxg-pill">RPM: Rocky / Alma / RHEL 9 &amp; 10</span>
</div>
<div class="nxg-next-steps">

Recommended setup order:

1. Check node & integration health in [System Overview](/guide/cluster-overview)
2. Register backend pools in [Upstreams & Certificates](/guide/upstreams-certificates)
3. Build a WAF policy in [Sensors & Threat Policies](/guide/sensors)
4. Expose your virtual host in [Services & Routing](/guide/services)

Download packages from [GitHub Releases](https://github.com/liberatti/nxguard/releases).

</div>
</div>
</div>

> [!TIP]
> Change the default `admin` password immediately after your first sign-in and configure either embedded DuckDB retention or [Elasticsearch &amp; Kibana SIEM](/guide/observability-siem) for continuous telemetry.

## ⚖️ Limitation of Liability

**Disclaimer of Warranty**: This software is provided "AS IS", without warranty of any kind, express or implied. The author(s) and contributor(s) shall not be liable for any claim, damages, or other liability, whether in an action of contract, tort, or otherwise, arising from, out of, or in connection with the software or the use or other dealings in the software.

**Use at Your Own Risk**: You are solely responsible for any decisions made or actions taken based on the data provided by NXGuard.

## 📄 License

Licensed under the **Apache License 2.0**. See [LICENSE](https://github.com/liberatti/nxguard/blob/main/LICENSE) for full details.
