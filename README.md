# Mubsir App

**A role-based security monitoring and insider-activity investigation dashboard.**

Mubsir App is the web application component of the Mubsir project. It provides separate administrative and security-analyst workspaces for reviewing security alerts, examining employee activity, managing system accounts, and recording security-relevant actions. The application is built with Plotly Dash and Flask, uses PostgreSQL for persistent data, and communicates with a separately deployed Mubsir detection API over HTTPS.

> **Project status — Maintained:** This repository is maintained as part of the ongoing Mubsir project. Bug fixes, security improvements, and documentation updates are handled as the application evolves.

[Project structure](docs/PROJECT_STRUCTURE.md)

---

## 1. What is included?

This repository contains the **Mubsir web dashboard application**. It is not the complete AI detection platform by itself.

Included:
- The Dash/Flask web application and its page callbacks.
- Administrator and Security Analyst interfaces.
- Authentication, password handling, and TOTP multi-factor authentication flows.
- PostgreSQL data-access and service modules used by the dashboard.
- The HTTPS client used to communicate with the separate Mubsir detection API.
- CSS styles, logo assets, and application visual components.

Not included in this repository:
- The AI model training code, model weights, or model-serving API implementation.
- The production database itself, database credentials, or a complete SQL schema/migration package.
- Production TLS private keys, deployment certificates, API keys, encryption keys, or `.env` files.
- Server-specific Nginx, systemd, or production Gunicorn configuration.

The dashboard expects the required PostgreSQL tables and the Mubsir detection API to be provisioned separately. See [Configuration](#5-configuration) and [Deployment notes](#7-deployment-notes).

## 2. Main capabilities

### Administrator workspace

- **System Overview:** summary of alerts, account activity, employee directory information, and recent alerts.
- **User Management:** review and manage system user accounts and their access status.
- **Insider Management:** search, filter, view, and manage employee directory records.
- **Audit Logs:** review recorded user and system activities, including security-relevant administrative actions.

### Security Analyst workspace

- **Dashboard:** view detection summaries and activity indicators for a selected date range.
- **Run Today:** request a new demo-day computation through the external Mubsir API and follow its execution status.
- **Alerts:** browse alerts and open their details.
- **Alert Assessment:** record an analyst assessment for an alert.
- **User Investigation:** inspect employee activity and risk-related indicators, including channel-switching views where data is available.

### Authentication and account protection

- Login and account-registration workflows.
- TOTP-based multi-factor authentication setup and verification.
- Argon2id password hashing; legacy bcrypt hashes can be verified for migration compatibility.
- Password policy checks requiring at least 12 characters, including uppercase, lowercase, a number, and a special character.
- Login lockout after five consecutive failed attempts: the first lockout lasts 15 minutes and a repeated lockout lasts 30 minutes.
- Role-aware routing for **Administrator** and **Security Analyst** accounts.

## 3. Technology stack

| Area | Technology |
|---|---|
| Web application | Python, Plotly Dash, Flask |
| UI and charts | Dash components, Plotly, CSS |
| Database access | SQLAlchemy, psycopg, PostgreSQL |
| Data processing | pandas |
| Password security | Argon2id, bcrypt compatibility |
| MFA | PyOTP, QR Code generation |
| Encryption and cryptographic utilities | cryptography (Fernet, HKDF, HMAC usage) |
| API integration | requests over HTTPS with certificate verification |

Exact Python package versions are pinned in [`requirements.txt`](requirements.txt). The archive does not declare a single supported Python runtime version; use the Python version validated by the deployment environment.

## 4. Application architecture

```mermaid
flowchart LR
    U[Administrator / Security Analyst] --> B[Web Browser]
    B --> RP[HTTPS Reverse Proxy]
    RP --> APP[Flask + Dash Application]
    APP --> DB[(PostgreSQL Database\nTLS verified)]
    APP --> API[Mubsir Detection API\nHTTPS + API Key + CA verification]
    API --> AI[External Detection / AI Service]
```

The Dash application is the presentation and workflow layer. It reads and writes application data in PostgreSQL and sends detection requests to the separately operated Mubsir API. The AI/model service is outside this repository.

## 5. Configuration

### 5.1 Environment variables

Copy the template and fill in values for your own environment:

```bash
cp .env.example .env
```

On Windows PowerShell:

```powershell
Copy-Item .env.example .env
```

| Variable | Required | Purpose |
|---|---:|---|
| `DB_USER` | Yes | PostgreSQL username |
| `DB_PASSWORD` | Yes | PostgreSQL password |
| `DB_HOST` | Yes | PostgreSQL server hostname or address |
| `DB_PORT` | No | PostgreSQL port; defaults to `5432` |
| `DB_NAME` | Yes | Database name |
| `DB_SSL_ROOT_CERT` | No (uses the default path if omitted) | Path to the trusted PostgreSQL CA certificate; defaults to `/etc/ssl/certs/mubsir-db-ca.crt` |
| `MUBSIR_SESSION_SECRET` | Yes | Flask session-signing secret |
| `MUBSIR_API_URL` | Required for API actions | Base URL of the Mubsir API; must use `https://` |
| `MUBSIR_API_KEY` | Required for API authentication | API key sent in the `X-API-Key` header |
| `MUBSIR_API_CA` | Required for API actions | Path to the CA certificate used to verify the API TLS certificate |

`database/data_access.py` loads the root `.env` file. Do not put real values in `.env.example` or in source code.

### 5.2 Generate the application secrets

Generate a Flask session secret:

```bash
python -c "import secrets; print(secrets.token_urlsafe(48))"
```

Generate the Fernet key used by the MFA and encrypted-field services. Run this once in the project root:

```bash
python -c "from cryptography.fernet import Fernet; from pathlib import Path; Path('.encryption_key').write_bytes(Fernet.generate_key())"
```

Restrict access to the key file on Linux:

```bash
chmod 600 .encryption_key
```

**Important:** keep a protected backup of `.encryption_key`. Existing encrypted MFA secrets and encrypted personal data depend on the original key. Do not replace it casually or commit it to GitHub.

### 5.3 Certificates

- Provide the PostgreSQL CA certificate at the path configured by `DB_SSL_ROOT_CERT`.
- Provide the Mubsir API CA certificate at the path configured by `MUBSIR_API_CA`.
- Certificates and private keys are environment-specific and are intentionally excluded from this repository.
- The API client refuses plain HTTP and verifies the API certificate before sending the API key.

## 6. Installation and local startup

### Prerequisites

- A compatible Python installation.
- Access to a provisioned PostgreSQL database with the tables expected by the application.
- Access to a separately deployed Mubsir detection API for detection-related actions.
- The appropriate database and API CA certificates.

### Install dependencies

```bash
git clone <YOUR_GITHUB_REPOSITORY_URL>
cd Mubsir-App
python -m venv .venv
```

Activate the virtual environment.

Linux / macOS:

```bash
source .venv/bin/activate
```

Windows PowerShell:

```powershell
.venv\Scripts\Activate.ps1
```

Install the pinned dependencies:

```bash
python -m pip install --upgrade pip
pip install -r requirements.txt
```

Configure `.env`, create `.encryption_key`, and install the required CA certificates before starting the application.

### Run the application

```bash
python app.py
```

The development entry point binds to `127.0.0.1:8050`. The application sets its session cookie as `Secure`, so browser sessions require HTTPS. For local testing, use an HTTPS development proxy or an approved local TLS setup; do not disable secure cookies in a production deployment.

## 7. Deployment notes

- The Flask WSGI application object is exported as `server` from `app.py` (`app:server`).
- Run production deployments behind a trusted HTTPS reverse proxy and a production WSGI server such as Gunicorn.
- Gunicorn and Nginx deployment configuration are not included in this source archive; install and configure them in the deployment environment.
- The application uses `ProxyFix` with one trusted proxy hop. Only enable this configuration when the app is behind the expected trusted reverse proxy; do not expose the WSGI server directly to untrusted clients.
- PostgreSQL connections use TLS certificate verification (`sslmode=verify-full`). The CA path is configurable with `DB_SSL_ROOT_CERT`.
- The detection API connection requires HTTPS, an API key, and a trusted CA certificate.
- The database schema and migrations are managed outside this repository. Prepare the schema and required roles/permissions before running the app.

## 8. Security controls implemented in the application

The following controls are visible in the current source code:

| Control | Implementation in this repository |
|---|---|
| Authentication | Login and registration services; database-backed account checks |
| Authorization | Administrator / Security Analyst role separation; role is re-read from PostgreSQL when routing requests |
| Password storage | Argon2id hashing (`time_cost=3`, `memory_cost=65536`, `parallelism=4`, 32-byte hash, 16-byte salt); bcrypt verification compatibility |
| Multi-factor authentication | TOTP verification and QR-based enrollment; stored MFA secrets are encrypted with Fernet |
| Account lockout | Five consecutive failed attempts trigger a 15-minute first lockout; repeated lockouts last 30 minutes |
| Session protection | HttpOnly, Secure, and SameSite=Lax session cookies; 30-minute permanent session lifetime |
| Database transport | PostgreSQL TLS with CA and hostname verification |
| API transport | HTTPS-only API client; certificate validation before sending the API key |
| Sensitive-field protection | Fernet encryption with a derived HMAC-SHA256 blind-index key for supported encrypted-field searches |
| Input validation | Shared validation functions for identifiers, names, email, OTP, search values, dates, and related inputs |
| Database query safety | SQLAlchemy parameterized text queries are used across data-access modules |
| Auditability | Audit events for user and system activities, including denied access and detection actions |
| Error handling | Shared callback error handling and user-facing database/API error states |

These controls describe the application code; they do not replace secure server configuration, database permissions, backup protection, monitoring, or a security assessment before production use.

## 9. Project structure

The repository is separated by responsibility:

- `auth/` — login, signup, password utilities, MFA setup, and TOTP verification.
- `components/` — shared layout components, visual elements, error handling, and the detection run workflow.
- `database/` — database connection management, data-access modules, encryption, caching, evidence handling, and API client.
- `pages/admin/` — administrative overview, user management, insider management, and audit logs.
- `pages/analyst/` — analyst dashboard, alert list/details/assessment, and employee investigation.
- `assets/` — logos, favicon, and organized CSS stylesheets.
- `docs/` — project documentation and detailed file tree.

See [docs/PROJECT_STRUCTURE.md](docs/PROJECT_STRUCTURE.md) for the detailed file-by-file tree.

## 10. Maintenance, security, and contributions

**Maintenance:** Before deploying changes, review dependency updates for compatibility, back up the PostgreSQL database and the existing `.encryption_key`, and verify the environment variables and database/API TLS certificates. After deployment, confirm that the application service starts correctly and test the main authentication, role-based access, alert, audit-log, and API workflows. Keep the encryption key and all deployment credentials backed up securely; never replace the encryption key without a planned migration. The supplied source archive does not include an automated test suite or CI workflow.

**Security:** Mubsir includes application-level controls such as role-based access, Argon2id password hashing, TOTP multi-factor authentication, audit logging, input validation, and TLS certificate verification for database and API connections. Never commit `.env` files, passwords, API keys, encryption keys, private certificates, or production data. Report suspected vulnerabilities privately to the project maintainers rather than posting sensitive details in a public issue.

**Contributions:** Keep changes focused and follow the existing project structure. Preserve input validation and authorization checks, test affected workflows in a non-production environment, and describe the change and validation performed when submitting a pull request.

## 11. Known integration requirements

The application cannot run as a fully functional standalone demo from this repository alone. It depends on:

1. A PostgreSQL database with the tables and columns expected by the data-access modules.
2. A compatible Mubsir detection API for the `Run Today` workflow and API status integration.
3. Correct database and API CA certificates.
4. A persistent `.encryption_key` and a strong `MUBSIR_SESSION_SECRET`.

The repository does not currently provide database bootstrap SQL, a full migration history, model weights, or the external detection API implementation.

## 12. License and academic use

No `LICENSE` file is included in this repository. Add a license only after the project owners have agreed on the permitted reuse and distribution terms. Until then, do not assume that the source code, name, or assets may be reused or redistributed under an open-source license.

---

**Repository name:** `Mubsir-App`  
**Suggested GitHub description:** `Mubsir security monitoring dashboard for role-based alert review, insider-activity investigation, and integration with an external AI detection API.`
