---
description: Deploy NXGuard with Docker Compose, understand the NGINX/LuaJIT/ModSecurity v3 architecture, and complete your first console sign-in.
---

# Introduction & Quick Start

**NXGuard** is an enterprise API Gateway, reverse proxy, and Web Application Firewall built on **NGINX 1.31**, **OpenResty / LuaJIT**, **ModSecurity v3.0.14**, and **OWASP CRS 4.25+**. It combines sub-millisecond edge reputation checks powered by **IPXA** with dual telemetry (embedded **DuckDB** or **Elasticsearch / Kibana**), versioned configuration snapshots, and AI-assisted SecLang rule analysis.

## Architecture Overview

Every incoming request flows through three stages before reaching your upstream applications:

1. **Ingress & LuaJIT Edge Pre-Flight**: NGINX worker threads evaluate IPXA GeoIP country blocks, RBL threat feeds, rate limits, and bypass lists in microseconds.
2. **ModSecurity v3 & OWASP CRS Evaluation**: Deep Layer 7 inspection runs against OWASP CRS 4.25+ and custom SecLang categories (`11000–11999`) with per-route enforcement modes.
3. **Versioned Control Plane & Dual Telemetry**: Audit events are indexed locally in DuckDB or streamed to Elasticsearch/Kibana, while every configuration change receives an immutable **RFC 8785** hash snapshot.

![NXGuard System Architecture Diagram](/assets/architecture_diagram.png)

## Quick Start with Docker Compose

Create a `docker-compose.yml` file to run a single-node NXGuard gateway together with IPXA:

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
    ports:
      - "5000:5000"   # Management Console & API
      - "80:80"       # HTTP Gateway
      - "443:443"     # HTTPS Gateway
    volumes:
      - nxguard_data:/data

  ipxa:
    image: liberatti/ipxa:latest
    restart: unless-stopped
    volumes:
      - ipxa_data:/data

volumes:
  nxguard_data:
  ipxa_data:
```

Start the stack:

```bash
docker compose up -d
```

> [!WARNING]
> Always replace `JWT_SECRET_KEY` with a strong random secret before exposing NXGuard outside localhost. In multi-node clusters, all Gunicorn workers and nodes must share the same `JWT_SECRET_KEY`.

## First Console Sign-In

| Setting | Default Value |
|---|---|
| Console URL | `http://localhost:5000/nxg` |
| Administrator | `admin@nxguard.local` |
| Initial Password | `admin` |
| Gateway Ingress Ports | `80` (HTTP) / `443` (HTTPS) |

> [!TIP]
> After signing in, change the default password and follow this recommended setup order:
> 1. Verify cluster and integration health in [System Overview & Cluster](/guide/cluster-overview).
> 2. Create backend pools in [Upstreams & Certificates](/guide/upstreams-certificates).
> 3. Configure a reusable security policy in [Sensors & Threat Policies](/guide/sensors).
> 4. Expose your application in [Services & Routing](/guide/services).
