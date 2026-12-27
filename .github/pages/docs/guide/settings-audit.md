---
description: Configure global gateway settings, PKI/CA, Elasticsearch/Kibana Connect & Setup, RFC 8785 snapshots, DeepDiff comparison, and 1-click rollback.
---

# Settings, Audit & Rollback

NXGuard centralizes platform configuration in **Settings** (`/nxg/settings`) and tracks every configuration revision in an immutable **Configuration Audit & History** log (`/nxg/settings/audit`).

## Global Configuration

Use **Settings** to manage:

- **Network & Listeners**: Base gateway ports and proxy defaults.
- **Internal CA & ACME / DNS**: Automated certificate issuance and internal PKI trust store.
- **Logs & Retention**: Switch between embedded DuckDB retention policies or external Elasticsearch/Kibana clusters using the dedicated **Connect & Setup** actions.
- **IPXA Threat Intelligence**: Connection settings for GeoIP and RBL reputation lookups.
- **AI Providers**: Configure Gemini, Groq, or OpenAI credentials for automated SecLang rule analysis.

![Global Configuration screen showing platform settings, logging, and integration controls](/assets/snapshots/settings/global-settings.png)

> [!IMPORTANT]
> In **Elasticsearch / OpenSearch** setup, provisioning happens strictly when you click **Connect & Setup** — saving or applying settings will not overwrite custom Kibana saved objects unexpectedly.

---

## Configuration Audit & History

Every change applied to Services, Upstreams, Sensors, Certificates, or Settings creates a versioned snapshot in **Configuration Audit & History** (`/nxg/settings/audit`).

![Configuration Audit & History table with SCN, RFC 8785 hash, entity counts, diff, restore, and JSON export](/assets/snapshots/settings/audit-history.png)

### Columns & Actions

| Column / Action | Description |
|---|---|
| `Import Configuration` | Upload a previously exported JSON configuration snapshot |
| `STATUS` | Identifies the currently `ACTIVE` snapshot versus `ARCHIVED` history |
| `SCN` | Monotonically increasing System Change Number synchronized across all cluster nodes |
| `CREATED AT` | Timestamp when the snapshot was recorded |
| `RFC 8785 HASH` | Deterministic canonical hash with quick copy button for integrity verification |
| `CONFIGURED ENTITIES` | Compact summary counts for services, upstreams, sensors, and certificates |
| `View Diff` | Visual **DeepDiff** comparison showing exact added, removed, or changed properties |
| `Restore This Version` | One-click rollback to any archived snapshot |
| `Download JSON` | Export the full snapshot for backup or promotion between environments |
| `Prune History` | Removes old snapshots exceeding `retain_versions` while keeping the active SCN and a consolidated baseline |

> [!TIP]
> Before major rule or routing updates, download the current `ACTIVE` JSON snapshot as an offline checkpoint alongside the automatic archived history.
