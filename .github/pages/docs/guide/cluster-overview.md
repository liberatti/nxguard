---
description: Monitor multi-node main and worker clusters, lightweight SCN synchronization (/nxg/api/config/scn), gateway resources, and live integration health.
---

# System Overview & Cluster

The **System Overview** screen (`/nxg/system-overview`) gives operators a single operational pane to monitor the gateway cluster, configuration synchronization (**SCN**), live integrations, and core resource totals.

![System Overview showing cluster nodes, SCN sync status, gateway resources, and integrations](/assets/snapshots/overview/system-overview.png)

## Cluster Nodes & SCN Synchronization

NXGuard supports a **main + worker** horizontal architecture:

- The **main** node hosts the management console, DuckDB control-plane database, and authoritative configuration store.
- Each **worker** node exposes the high-throughput HTTP/HTTPS gateway and participates in cluster synchronization.
- Both `main` and `worker` nodes appear under **Cluster Nodes** and **Active Nodes** with their live health status and applied **SCN** (System Change Number).

> [!NOTE]
> Worker nodes perform lightweight SCN polling against `/nxg/api/config/scn` and fetch the full configuration bundle **only when the SCN has changed**, avoiding unnecessary control-plane traffic and reloads.

## Gateway Resources

The overview summarizes the health and availability of your configured entities at a glance:

| Resource | Displayed Ratio | Meaning |
|---|---|---|
| **Services** | `active / total` | Enabled virtual hosts versus total registered services |
| **Upstreams** | `healthy / unhealthy` | Backend pools passing active healthchecks versus degraded pools |
| **Certificates** | `valid / expired` | Valid TLS certificates versus expired entries requiring renewal |

## Integration Health

Before sending production traffic, confirm the status cards for external integrations:

- **Elasticsearch**: Cluster connectivity and index template readiness.
- **Kibana / OpenSearch Dashboards**: Dashboard service availability for SIEM analytics.
- **IPXA**: Live GeoIP and RBL threat-intelligence API connectivity.
- **AI Provider**: Configured LLM integration (Gemini, Groq, or OpenAI) for SecLang rule review.

> [!TIP]
> If a worker shows an older SCN after a configuration update, open [Settings, Audit & Rollback](/guide/settings-audit) to verify whether the latest configuration snapshot has been applied.
