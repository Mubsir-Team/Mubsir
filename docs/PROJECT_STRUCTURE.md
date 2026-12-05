# Project Structure

This document describes the actual directory layout included in this repository. The tree excludes environment-specific certificates, credentials, generated files, and local virtual environments.

## Top-level responsibilities

| Path | Responsibility |
|---|---|
| `app.py` | Flask/Dash initialization, page routing, role checks, and callback registration. |
| `auth/` | Login, signup, password utilities, MFA setup, and TOTP verification. |
| `components/` | Shared UI elements, sidebar/layout, visuals, error handling, and the Run Today interaction. |
| `database/` | PostgreSQL engines, data-access modules, encryption, result caching, evidence helpers, and Mubsir API client. |
| `pages/admin/` | Administrator overview, user management, insider management, and audit logs. |
| `pages/analyst/` | Analyst dashboard, alert workflows, and employee investigation. |
| `assets/` | Logo, favicon, base/component/page CSS. |
| `docs/` | Detailed project structure documentation. |

## Detailed file tree

```text
Mubsir-App/
├── assets/
│   ├── css/
│   │   ├── base/
│   │   │   ├── global.css
│   │   │   └── variables.css
│   │   ├── components/
│   │   │   ├── auth.css
│   │   │   ├── components.css
│   │   │   ├── help_card.css
│   │   │   └── visuals.css
│   │   └── pages/
│   │       ├── admin_overview.css
│   │       ├── alerts.css
│   │       ├── audit_logs.css
│   │       ├── dashboard.css
│   │       ├── insider_management.css
│   │       ├── login.css
│   │       ├── mubsir_insights.css
│   │       ├── signup.css
│   │       ├── two_factor.css
│   │       ├── user_investigation.css
│   │       └── user_management.css
│   ├── favicon.ico
│   ├── mubsir_lens.png
│   └── mubsir_logo.png
├── auth/
│   ├── login/
│   │   ├── login_audit.py
│   │   ├── login_callbacks.py
│   │   ├── login_page.py
│   │   └── login_service.py
│   ├── services/
│   │   ├── __init__.py
│   │   └── password_utils.py
│   ├── signup/
│   │   ├── signup_callbacks.py
│   │   ├── signup_data_access.py
│   │   ├── signup_page.py
│   │   └── signup_service.py
│   ├── tfa/
│   │   ├── tfa_callbacks.py
│   │   ├── tfa_page.py
│   │   └── tfa_service.py
│   ├── tfa_setup/
│   │   ├── tfa_setup_callbacks.py
│   │   ├── tfa_setup_page.py
│   │   └── tfa_setup_service.py
│   ├── __init__.py
│   └── auth_layout.py
├── components/
│   ├── __init__.py
│   ├── alert_context.py
│   ├── cards.py
│   ├── colors.py
│   ├── Confirmation_modal.py
│   ├── error_handling.py
│   ├── help_card.py
│   ├── layout.py
│   ├── mubsir_run_button.py
│   ├── sidebar.py
│   └── visuals.py
├── database/
│   ├── audit_logs_data_access.py
│   ├── behaviour_data_access.py
│   ├── data_access.py
│   ├── demo_day_reset.py
│   ├── field_encryption.py
│   ├── insider_management_data_access.py
│   ├── mubsir_api.py
│   ├── mubsir_evidence.py
│   ├── result_cache.py
│   └── system_user_personal_data.py
├── docs/
│   └── PROJECT_STRUCTURE.md
├── pages/
│   ├── admin/
│   │   ├── audit_logs/
│   │   │   ├── audit_events.py
│   │   │   ├── audit_logs_callbacks.py
│   │   │   ├── audit_logs_page.py
│   │   │   └── audit_logs_service.py
│   │   ├── insider_management/
│   │   │   ├── __init__.py
│   │   │   ├── insider_management_callbacks.py
│   │   │   ├── insider_management_page.py
│   │   │   └── insider_management_service.py
│   │   ├── overview/
│   │   │   ├── overview_callbacks.py
│   │   │   ├── overview_data_access.py
│   │   │   ├── overview_page.py
│   │   │   └── overview_service.py
│   │   └── user_management/
│   │       ├── user_management_callbacks.py
│   │       ├── user_management_data_access.py
│   │       ├── user_management_page.py
│   │       └── user_management_service.py
│   ├── analyst/
│   │   ├── alerts/
│   │   │   ├── assessment/
│   │   │   │   ├── __init__.py
│   │   │   │   ├── callbacks.py
│   │   │   │   ├── data_access.py
│   │   │   │   ├── page.py
│   │   │   │   └── service.py
│   │   │   ├── details/
│   │   │   │   ├── __init__.py
│   │   │   │   ├── callbacks.py
│   │   │   │   ├── data_access.py
│   │   │   │   ├── page.py
│   │   │   │   └── service.py
│   │   │   └── list/
│   │   │       ├── __init__.py
│   │   │       ├── callbacks.py
│   │   │       ├── data_access.py
│   │   │       ├── page.py
│   │   │       └── service.py
│   │   ├── dashboard/
│   │   │   ├── __init__.py
│   │   │   ├── dashboard_callbacks.py
│   │   │   ├── dashboard_data_access.py
│   │   │   ├── dashboard_page.py
│   │   │   └── dashboard_service.py
│   │   ├── investigation/
│   │   │   ├── __init__.py
│   │   │   ├── investigation_callbacks.py
│   │   │   ├── investigation_data_access.py
│   │   │   ├── investigation_page.py
│   │   │   ├── investigation_service.py
│   │   │   └── risk_levels.py
│   │   └── wording.py
│   └── __init__.py
├── .env.example
├── .gitignore
├── README.md
├── app.py
├── input_validation.py
└── requirements.txt
```

## Important implementation notes

- Most page directories separate layout (`*_page.py` or `page.py`), callbacks, service logic, and data access.
- `database/data_access.py` owns the shared PostgreSQL engine and database-backed role lookup.
- `database/mubsir_api.py` is the HTTPS client for the separately deployed detection API.
- `auth/services/password_utils.py` implements password hashing and policy checks.
- `auth/tfa/tfa_service.py` implements TOTP operations and MFA-secret encryption.
- `input_validation.py` contains shared validation helpers.
- The current repository package does not include a database schema/migration package, AI model code, or the API server implementation.
