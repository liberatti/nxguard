---
description: Organize OWASP CRS 4.25+ phases (P1–P6), create custom SecLang rules (11000–11999), import ZIP bundles, and tune detections with AI-assisted review.
---

# Rule Categories & AI Review

The **Rule Categories** module (`/nxg/rule-categories`) organizes OWASP Core Rule Set (CRS) files and custom SecLang rule packs by execution phase, scope, sequence, and provider.

![Rule Categories screen with SecLang ZIP import, phase/scope/provider filters, and System Protected badges](/assets/snapshots/rules/rule-categories.png)

## Browsing & Filtering Categories

| Control / Column | Description |
|---|---|
| `Import SecLang (.zip)` | Upload external `.conf` rule bundles directly through the console |
| `Create` | Create a new custom rule category |
| Search input | Filter categories by name, ID, or phase (`Search categories by name, ID or phase...`) |
| `Phase` | Filter by ModSecurity execution phase (`P1` through `P6`) |
| `Scope` | Narrow to `Request` or `Response` inspection rules |
| `Provider` | Separate `core-rule-set` defaults from custom providers |
| `SEQUENCE` | Execution order (`#10`, `#20`, ..., `#270`) determining rule evaluation order |
| `System Protected` | Badge marking core OWASP CRS categories so they cannot be accidentally deleted |

## Custom Rule ID Range

When authoring custom ModSecurity rules inside NXGuard, use the reserved custom range (`11000–11999`) to avoid collisions with OWASP CRS rules (`900000+`).

## AI-Assisted Rule Review

When investigating blocked transactions or tuning noisy categories, NXGuard's AI Security Assistant can analyze triggered events and suggest ready-to-use SecLang rules:

- Compares the **previous rule** side-by-side against the **modified rule** so operators see exactly what changes.
- Generates rules configured to emit both **log and auditlog** entries by default, with clear `msg` and `logdata` fields for easier SIEM triage.
- Provides one-click copy icons directly over generated `SecRule` snippets.

> [!TIP]
> After importing or updating a custom rule category, attach it to your target [Sensor](/guide/sensors) under the **Security Inspection** tab and test in **Monitor Only** mode before switching to blocking.
