---
description: Manage backend upstream pools, active healthchecks, sticky sessions, Internal CA, ACME/Let's Encrypt, and mTLS certificates in NXGuard.
---

# Upstreams & Certificates

Services route traffic to **Upstreams** (backend server pools) and terminate encrypted traffic with **Certificates** managed centrally in NXGuard's PKI store.

## Upstreams & Health Checks

Open **Upstreams** (`/nxg/upstreams`) to configure backend targets, protocols (`HTTP`, `HTTPS`, `AJP`), load balancing, sticky sessions, and active health checks.

![Upstreams list with Health, Protocol, and In Use filters plus target chips](/assets/snapshots/upstreams/list.png)

### Filtering & Columns

- **Filters**: Quickly isolate degraded pools with **Health** (`Healthy` / `Unhealthy`), **Protocol**, **In Use** (referenced by at least one route), and text search.
- **Sticky Sessions**: Pools configured for session affinity display a `Sticky` badge next to the upstream name.
- **Targets**: Lists backend `host:port` endpoints participating in the pool.
- **In Use**: Shows how many routes currently point to each upstream, preventing accidental removal of active pools.

> [!TIP]
> Filter by **Health = Unhealthy** during incidents to immediately identify backend pools failing health probes without scrolling through healthy services.

---

## Certificates & PKI

Open **Certificates** (`/nxg/certificates`) to manage self-signed Internal CA certificates, automated ACME / Let's Encrypt certificates, and uploaded custom PEM pairs.

![Certificates list with Status and In Use filters, provider badges, subjects, and renewal status](/assets/snapshots/certificates/list.png)

| Column | Description |
|---|---|
| `STATUS` | Visual validity indicator; click the icon to open **Certificate Details** |
| `NAME` | Friendly certificate identifier (e.g. `nxguard.local`) |
| `PROVIDER` | Issuance source (`SELF` / Internal CA, `ACME`, or custom PEM) |
| `SUBJECTS` | Common Name and Subject Alternative Names (SANs) covered by the certificate |
| `IN USE` | Count of services currently referencing the certificate (e.g. `1 service`) |
| `PENDING RENEWAL` | Highlights certificates queued for renewal |

> [!NOTE]
> Use the **Status** and **In Use** filters together to locate expiring certificates that are actively bound to production services.
