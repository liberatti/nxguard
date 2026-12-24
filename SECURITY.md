# Security Policy

## 🛡️ Supported Versions

Security fixes are provided only for the latest released version of NXGuard. Older releases do not receive patches; upgrade to the latest release.

| Version        | Supported          |
| -------------- | ------------------ |
| Latest release | :white_check_mark: |
| Older releases | :x:                |

---

## 🚨 Reporting a Vulnerability

The NXGuard team takes security reports seriously and appreciates responsible disclosure. Reports may be written in English or Portuguese (pt-BR).

Please **do not** report security vulnerabilities through public issues or pull requests.

### Private Reporting

Use one of the following private channels:

1. **GitHub Security Advisory (preferred):** Submit a report through [GitHub Private Vulnerability Reporting](https://github.com/liberatti/nxguard/security/advisories/new).
2. **Email:** If private reporting is unavailable, email the maintainer at [liberatti.gustavo@gmail.com](mailto:liberatti.gustavo@gmail.com).

### What to Include in Your Report

- A clear description of the vulnerability and its potential impact.
- Step-by-step reproduction instructions or a proof of concept (PoC).
- The affected component (for example, the OpenResty engine, ModSecurity rules, Management API, or web UI) and the NXGuard version.
- Relevant environment details, such as the operating system, Docker version, and deployment configuration.
- Any proposed remediation or mitigation, if available.

### Scope

In scope: vulnerabilities in NXGuard code, configuration templates, packaging, and default settings (for example, authentication or authorization bypass, injection, SSRF, secret exposure, and gateway configuration flaws).

Generally out of scope:

- Bypasses of individual OWASP CRS rules and false positives. Report these as regular issues.
- Denial of service through volumetric traffic.
- Findings from automated scanners without a demonstrated impact.
- Vulnerabilities in third-party components with no NXGuard-specific exposure. Report these upstream.

### Response and Disclosure Process

- **Acknowledgment:** We aim to acknowledge your report within 48 hours.
- **Triage:** We aim to validate the report and assess its severity within 7 days.
- **Fix and testing:** We develop and verify a patch. Timelines depend on severity and complexity, and we will keep you informed of progress.
- **Disclosure:** Once a fix is available, we publish a release with the patch and a security advisory, crediting the reporter unless you prefer to remain anonymous. We ask that you keep the issue confidential until then.

### Safe Harbor

We will not pursue legal action against researchers who act in good faith: avoid privacy violations, data destruction, and service disruption, test only against systems they own or are authorized to test, and follow this policy.

---

## 🔒 Security Best Practices for NXGuard Deployments

> [!WARNING]
> NXGuard ships with a default administrator account (`admin@nxguard.local` / `admin`). Change this password immediately after the first sign-in on any non-local environment.

When deploying NXGuard in production:

- **Secret management:** Never commit configuration files, API tokens, or secrets to version control. Provide `JWT_SECRET_KEY` and `NXGUARD_API_KEY` through environment variables or a secrets manager, and use the same `JWT_SECRET_KEY` on every node and worker.
- **TLS:** Require HTTPS (TLS 1.2 or later) for all externally accessible endpoints and the management console.
- **Management interface:** Do not expose the management console and API (port `5000`) to the public internet. Bind it to localhost or a trusted network, or place it behind a TLS-terminating proxy or VPN.
- **Cluster traffic:** Restrict communication between the control plane and replica nodes to a trusted network, and keep `NXGUARD_API_KEY` confidential.
- **WAF maintenance:** Keep the ModSecurity engine and the OWASP Core Rule Set (CRS) up to date by upgrading to the latest NXGuard release.
- **AI integrations:** If you enable the AI Security Assistant, treat API keys for Gemini, Groq, or OpenAI as secrets and rotate them periodically. Request data sent to these providers may contain sensitive information, so review your data-handling requirements first.
- **Backups:** Back up the `/data` volume regularly and protect the backups, since they contain configuration, certificates, and logs.
- **Network isolation:** Restrict access to internal ports and administrative interfaces to trusted networks or internal VPCs.
