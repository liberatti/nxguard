---
description: Build reusable WAF sensor policies combining IPXA GeoIP blocking, 21 RBL feeds, Trusted Feeds, ModSecurity anomaly scoring, and Explain with AI.
---

# Sensors & Threat Policies

A **Sensor** is a reusable security profile attached to one or more Service routes. It unifies **IPXA edge reputation controls** (GeoIP blocking, RBL threat feeds, and trusted feed lists) with **ModSecurity v3 / OWASP CRS** Layer 7 inspection.

Open **Sensors** (`/nxg/sensors`) and click any sensor to edit it (`/nxg/sensors/edit/:id`). The editor has two tabs: **General** and **Security Inspection**.

---

## Tab 1: General

The **General** tab defines the sensor identity and edge IP reputation controls evaluated by LuaJIT before ModSecurity runs.

![Sensor Edit — General tab with GeoIP blocking, categorized RBL feeds, and Trusted Feeds profiles](/assets/snapshots/sensors/edit-general.png)

### Key Sections

- **`Name` & `Description`**: Clear identifier and operational summary (e.g. `Default — Default sensor for web application`).
- **Geo Blocked Countries**: Click the `GeoIP` profile button to open the region/country blocking dialog.
- **RBL Blocking Feed**: Click the `RBL Providers` profile button to select threat intelligence feeds by category.
- **Trusted Feeds**: Click the `Trusted Feeds` profile button to exempt internal networks, CDNs, crawlers, or monitoring probes from RBL blocking.

> [!WARNING]
> Always keep your internal RFC 1918, loopback, and VPN ranges in **Trusted Feeds** when operating behind internal load balancers or corporate proxies to avoid blocking legitimate internal traffic.

### GeoIP Block Dialog

Click **`GeoIP: N Countries`** to search and select countries grouped across **6 expandable regions** (`View/Edit` toggles, group checkboxes, `Select All | Deselect All`, and ISO country codes):

![GeoIP Block profile selector dialog with continent accordions, search, and country checkboxes](/assets/snapshots/sensors/dialog-geoip.png)

| Region | Countries |
|---|---|
| `Africa` | 54 |
| `North America` | 3 |
| `South America` | 12 |
| `Asia` | 49 |
| `Europe` | 44 |
| `Oceania` | 14 |

Use the top search bar (`Search country or region...`) to filter quickly, review the selected count in the footer (`N countries selected`), and click **Save**.

### RBL Threat Feeds Block Dialog

Click **`N RBL Providers`** to enable threat intelligence feeds organized into **7 expandable categories** with search (`Search threat feed or category...`), group checkboxes, and `Select All | Deselect All`:

![RBL Threat Feeds Block dialog with categorized threat intelligence feeds](/assets/snapshots/sensors/dialog-rbl.png)

| Category | Example Feeds |
|---|---|
| `Tor Exit Nodes` (4) | `dan_tor_all`, `dan_tor_exit`, `tor_all`, `tor_exit` |
| `Malware C2` (4) | `abuse_ch_c2`, `binarydefense`, `ci_bad_guys`, `feodo_tracker` |
| `Brute Force` (3) | `blocklist_de`, `bruteforceblocker`, `greensnow` |
| `Web Attacks` (3) | Web exploit and scanner reputation lists |
| `Compromised Hosts` (2) | Known compromised host feeds |
| `Spam & Bogons` (3) | Spam sources and bogon/unallocated network lists |
| `Threat Intel` (2) | `firehol_level1`, `talos_intel` |

### Trusted Feeds Dialog

Click **`N Trusted Feeds`** to exempt trusted networks and services from RBL blocking across **4 expandable categories** with search (`Search trusted feed or category...`), group checkboxes, and `Select All | Deselect All`:

![Trusted Feeds profile selector dialog with private networks, CDNs, crawlers, and monitoring feeds](/assets/snapshots/sensors/dialog-trusted.png)

| Category | Feeds |
|---|---|
| `Private & Local Networks` (3) | `internal_networks`, `loopback_vpn`, `rfc1918_private` |
| `CDNs & Cloud Proxies` (3) | `akamai_edge`, `aws_cloudfront`, `cloudflare` |
| `Search Engine Crawlers` (4) | `applebot`, `bingbot`, `duckduckgo_bot`, `uptimerobot` |
| `Monitoring & Healthchecks` (1) | `pingdom` |

---

## Tab 2: Security Inspection

The **Security Inspection** tab tunes ModSecurity v3 anomaly scoring, attached OWASP CRS / custom SecLang categories, and individual rule activation.

![Sensor Edit — Security Inspection tab with Inspect Level, anomaly thresholds, category chips, and per-rule table](/assets/snapshots/sensors/edit-inspection.png)

### Thresholds & Global Controls

| Control | Purpose |
|---|---|
| `Inspect Level` | Controls OWASP CRS paranoia/inspection strictness (e.g. `3`) |
| `Inbound Score` | Anomaly score threshold for blocking malicious incoming requests (e.g. `8`) |
| `Outbound Score` | Anomaly score threshold for blocking sensitive outbound responses (e.g. `5`) |
| `Inspection Variables` | Expandable panel to inspect or customize ModSecurity variables |
| `Category` selector | Attaches additional [Rule Categories](/guide/rule-categories) to this sensor |

### Managing Attached Rule Categories & Rules

- Attached categories appear as interactive chips (e.g. `905-COMMON-EXCEPTIONS`, `911-METHOD-ENFORCEMENT`). Click a chip to load its rules below, or click its remove icon to detach the category from this sensor.
- Inside the selected category panel (`2 / 2 Rules`), use the filter input (`Filter rules by code, description, tag or severity...`) to locate rules quickly.
- Each rule row displays:
  - `CODE`: Clickable button opening **View rule details**.
  - `SEVERITY` & `DESCRIPTION`: Rule severity level, descriptive message, and CRS tags.
  - `ACTION`: Enforcement action such as `PASS` or block.
  - `ACTIVE`: Toggle switch to enable or disable individual rules for this sensor without editing global category files.

### Security Rule Details & Explain with AI

Click any rule's **`CODE`** button to open **Security Rule Details** and inspect its parsed parameters, ModSecurity `SecRule` statement, or JSON payload — with built-in AI explanations:

![Security Rule Details dialog showing AI Rule Explanation, parsed rule info, and SecRule preview](/assets/snapshots/sensors/dialog-rule-details-ai.png)

| Section / Control | Description |
|---|---|
| `Basic` / `Advanced` / `JSON` | Switch between simplified metadata, parsed `SecRule` inspection (`Advanced`), and raw JSON payload |
| `Explain with AI` | Generates a plain-language **AI Rule Explanation** describing the rule's purpose, trigger conditions, and potential false positives |
| Provider / Model Badge | Displays the active LLM used (e.g. `gemini · gemini-flash-lite-latest`) alongside a `Dismiss explanation` button |
| `PARSED RULE INFO` | Structured summary with `ID` (e.g. `911100`), `Phase` (`P1`), `Action` (`BLOCK`), `Severity` (`CRITICAL`), and `Description / Message` |
| `SecRule` Preview | Formatted ModSecurity `SecRule` statement with a one-click `Copy SecRule` button |

> [!NOTE]
> **Explain with AI** uses the LLM provider (Gemini, Groq, or OpenAI) configured in [Settings, Audit & Rollback](/guide/settings-audit).

Click **Save** when done so changes are recorded in a new configuration snapshot.
