
import os
import logging
from werkzeug.middleware.proxy_fix import ProxyFix
from datetime import timedelta
from dash import Dash, html, dcc, Input, Output, no_update, set_props
from flask import Flask, session
from urllib.parse import parse_qs
from input_validation import validate_alert_id, validate_user_id
from components.error_handling import global_callback_error_handler
from database.data_access import check_database_connection, get_current_role

from database.insider_management_data_access import find_employee_id
from components.layout import shell

# Admin Pages
from pages.admin.audit_logs.audit_logs_page import audit_logs_page
from pages.admin.audit_logs.audit_logs_service import safe_log_action
from pages.admin.overview.overview_page import overview_page
from pages.admin.overview.overview_callbacks import register_overview_callbacks
from pages.admin.user_management.user_management_page import user_management_page
from pages.admin.insider_management.insider_management_page import insider_management_page
from pages.admin.user_management.user_management_callbacks import (
    register_user_management_callbacks,
)


from pages.admin.insider_management.insider_management_callbacks import (
    register_insider_management_callbacks,
)

from pages.admin.audit_logs.audit_logs_callbacks import (
    register_audit_logs_callbacks,
)

# Analyst Pages
from pages.analyst.dashboard.dashboard_page import dashboard_page
from pages.analyst.dashboard.dashboard_callbacks import (
    register_dashboard_callbacks,
)
from components.mubsir_run_button import register_run_button_callbacks
from pages.analyst.alerts.list.page import alerts_page
from pages.analyst.alerts.details.page import alert_details_page
from pages.analyst.alerts.assessment.page import assessment_page
from pages.analyst.alerts.list.callbacks import register_alert_list_callbacks
from pages.analyst.alerts.details.callbacks import register_alert_details_callbacks
from pages.analyst.alerts.assessment.callbacks import register_assessment_callbacks

from pages.analyst.investigation.investigation_callbacks import (
    register_investigation_callbacks,
)

from pages.analyst.investigation.investigation_page import investigation_page

# Authentication Pages
from auth.signup.signup_page import signup_page
from auth.login.login_page import login_page as new_login_page

from auth.tfa.tfa_page import (
    two_factor_authentication_page
    as new_two_factor_authentication_page,
)

from auth.tfa_setup.tfa_setup_page import (
    mfa_setup_page as new_mfa_setup_page,
)

from auth.login.login_callbacks import register_login_callbacks
from auth.signup.signup_callbacks import register_signup_callbacks
from auth.tfa_setup.tfa_setup_callbacks import register_tfa_setup_callbacks
from auth.tfa.tfa_callbacks import register_tfa_callbacks



# --------------------------------------------------
# FLASK AND DASH INITIALIZATION
# --------------------------------------------------

logger = logging.getLogger(__name__)

server = Flask(__name__)

server.wsgi_app = ProxyFix(server.wsgi_app, x_for=1, x_proto=1, x_host=1)
# 1. Require a stable secret key
session_secret = os.environ.get("MUBSIR_SESSION_SECRET")

if not session_secret:
    raise RuntimeError(
        "MUBSIR_SESSION_SECRET is missing. "
        "Configure it in your environment."
    )

server.secret_key = session_secret

# 2. Secure session cookie settings
server.config.update(
    SESSION_COOKIE_HTTPONLY=True,
    SESSION_COOKIE_SECURE=True,
    SESSION_COOKIE_SAMESITE="Lax",
    PERMANENT_SESSION_LIFETIME=timedelta(minutes=30),
)

app = Dash(
    __name__,
    server=server,
    suppress_callback_exceptions=True,
    title="Mubsir",
    update_title=None,          # keep "Mubsir" in the tab: the database check every 2.5 s would show "Updating..."
    on_error=global_callback_error_handler,
)

# --------------------------------------------------
# HELPER FUNCTIONS
# --------------------------------------------------

def placeholder(title):
    return [
        html.H1(title, className="page-title"),
        html.Div(
            "This administrative page will be migrated after the analyst workflow.",
            className="panel",
        ),
    ]


def log_denied(pathname, required_role):
    """Record an attempt to open a page of another role. "/" is the address everyone starts from, not an attempt."""
    if pathname != "/":
        safe_log_action(
            user_id=session.get("user_id"),
            action="ACCESS_DENIED",
            entity_id=pathname,
            description=f"Tried to open {pathname}. {required_role} privileges are required.",
        )


def access_denied(message):
    return shell(
        html.Div(
            [
                html.H1("Access Denied"),
                html.P(message),
                
            ],
            className="panel",
        )
    )


# --------------------------------------------------
# MAIN LAYOUT
# --------------------------------------------------


app.layout = html.Div(
    [
        dcc.Location(id="url", refresh=False),
        # Connection monitor. Off while the database works: every callback that reads the database already reports
        # an outage (components/error_handling.py), which switches this on. It then checks every 5 seconds, announces
        # the recovery once, and switches itself off again.
        dcc.Interval(id="database-health-interval", interval=5000, n_intervals=0, disabled=True),
        dcc.Store(id="database-health-state", data="unknown"),

        html.Div(
            [
                html.Div(
                    [
                        html.Strong(
                            "",
                            id="global-error-title",
                        ),

                        html.Button(
                            "×",
                            id="global-error-close",
                            n_clicks=0,
                            type="button",
                            className="global-error-close",
                        ),
                    ],
                    className="global-error-header",
                ),

                html.P(
                    "",
                    id="global-error-message",
                    className="global-error-message",
                ),
            ],
            id="global-error-banner",
            hidden=True,
            className="global-error-banner",
        ),

        html.Div(id="root"),
    ]
)



# --------------------------------------------------
# CALLBACK REGISTRATION
# --------------------------------------------------

# Admin Pages
register_overview_callbacks(app)
register_user_management_callbacks(app)
register_insider_management_callbacks(app)
register_audit_logs_callbacks(app)
# Analyst Pages
register_dashboard_callbacks(app)
register_run_button_callbacks(app)
register_alert_list_callbacks(app)
register_alert_details_callbacks(app)
register_assessment_callbacks(app)
register_investigation_callbacks(app)
# Authintication Pages
register_login_callbacks(app)
register_signup_callbacks(app)
register_tfa_setup_callbacks(app)
register_tfa_callbacks(app)



# Global error banner close callback
@app.callback(
    Output("global-error-banner", "hidden"),
    Input("global-error-close", "n_clicks"),
    prevent_initial_call=True,
)
def close_global_error(n):
    if n:
        return True

    return no_update


@app.callback(
    Output("database-health-state", "data"),
    Input("database-health-interval", "n_intervals"),
    prevent_initial_call=True,
)
def monitor_database_connection(_):
    """During an outage only: check PostgreSQL every 5 seconds, announce the recovery, then stop checking."""
    if not session.get("logged_in"):
        set_props("database-health-interval", {"disabled": True})
        return "not_authenticated"

    try:
        connected = check_database_connection()
    except Exception:
        # Monitoring must never break the main application callback cycle.
        logger.exception("Unexpected database health-check failure.")
        return "monitor_error"

    previous_state = session.get("database_health_status")

    if connected is None:
        # A health-pool checkout timeout indicates local pool pressure. Do not
        # mislabel it as a PostgreSQL outage or announce a false recovery.
        return "pool_busy"

    if not connected:
        if previous_state != "disconnected":
            session["database_health_status"] = "disconnected"
            set_props(
                "global-error-title",
                {"children": "Database Connection Issue"},
            )
            set_props(
                "global-error-message",
                {
                    "children": (
                        "Mubsir cannot reach the database. "
                        "Your request may not be saved. Please wait while "
                        "the connection is being restored."
                    )
                },
            )
            set_props(
                "global-error-banner",
                {
                    "hidden": False,
                    "className": "global-error-banner database-error-toast",
                },
            )
        return "disconnected"

    set_props("database-health-interval", {"disabled": True})
    if previous_state != "connected":
        session["database_health_status"] = "connected"
    if previous_state == "disconnected":
        set_props(
            "global-error-title",
            {"children": "Database Connection Restored"},
        )
        set_props(
            "global-error-message",
            {"children": "The database connection is available again. You can continue working."},
        )
        set_props(
            "global-error-banner",
            {
                "hidden": False,
                "className": "global-error-banner database-recovered-toast",
            },
        )
    return "connected"



# --------------------------------------------------
# ROUTING
# --------------------------------------------------

AUTH_PAGES = ("/login", "/tfa", "/signup", "/setup")
ADMIN_PAGES = {
    "/admin": overview_page,
    "/admin/users": user_management_page,
    "/admin/insiders": insider_management_page,
    "/admin/logs": audit_logs_page,
}
ANALYST_PAGES = ("/", "/dashboard", "/alerts", "/investigation")
MFA_SETUP_STATUSES = ("DISABLED", "RESET_REQUIRED", "PENDING_SETUP", "ENABLED")


def _query_value(search, name, default=None):
    """One value of the address's query string ("?alert=ALT-0001&view=details")."""
    return parse_qs((search or "").lstrip("?")).get(name, [default])[0]


def _signed_out_page(pathname):
    """Pages that can be opened before signing in; anything else shows the login page."""
    if pathname == "/tfa" and session.get("mfa_pending"):
        return new_two_factor_authentication_page()

    if (
        pathname == "/setup"
        and session.get("mfa_pending")
        and session.get("pending_user_id")
        and session.get("pending_mfa_status") in MFA_SETUP_STATUSES
    ):
        return new_mfa_setup_page()

    if pathname == "/signup":
        return signup_page()

    # A step of the sign-in without its session: start again at /login, so
    # that the next step changes the address.
    if pathname in ("/tfa", "/setup"):
        return dcc.Location(id="login-redirect", pathname="/login", refresh=True)

    # Shown at once: redirecting here would load the whole application twice.
    return new_login_page()


def _admin_page(pathname, admin):
    if not admin:
        log_denied(pathname, "Administrator")
        return access_denied("Administrator privileges are required.")

    if pathname == "/logs":
        return shell(placeholder("Alert Logs"))

    return shell(ADMIN_PAGES[pathname](), pathname)


def _alerts_page(pathname, search):
    """The alert list, or one alert's details or assessment (?alert=ALT-0001&view=assessment)."""
    alert_id = _query_value(search, "alert")
    alert_view = _query_value(search, "view", "details")

    if alert_id:
        if not validate_alert_id(alert_id):
            return access_denied("Invalid alert ID.")

        if alert_view == "assessment":
            return shell(assessment_page(alert_id), pathname)

        if alert_view not in ("details", ""):
            return access_denied("Invalid alert view.")

        return shell(alert_details_page(alert_id), pathname)

    if alert_view not in ("details", ""):
        return access_denied("An alert must be selected first.")

    return shell(alerts_page(), pathname)


def _investigation_page(pathname, search):
    employee = _query_value(search, "user")
    if employee and validate_user_id(employee):
        safe_log_action(
            user_id=session.get("user_id"),
            action="INVESTIGATION_VIEWED",
            entity_id=find_employee_id(employee),
            description=f"Activity of employee {employee} was opened.",
        )
    return shell(investigation_page(search or ""), pathname)


def _analyst_page(pathname, search, analyst):
    if not analyst:
        log_denied(pathname, "Security Analyst")
        return access_denied("Security Analyst privileges are required.")

    if pathname == "/alerts":
        return _alerts_page(pathname, search)

    if pathname == "/investigation":
        return _investigation_page(pathname, search)

    return shell(dashboard_page(), pathname)


@app.callback(
    Output("root", "children"),
    Input("url", "pathname"),
    Input("url", "search"),
)
def route(pathname, search):
    """The page for an address. The role is read from the database on every request."""
    if not session.get("logged_in"):
        return _signed_out_page(pathname)

    role = get_current_role()
    admin = role == "Administrator"
    analyst = role == "Security Analyst"

    if not admin and not analyst:
        session.clear()
        return dcc.Location(id="invalid-session-redirect", pathname="/login", refresh=True)

    if pathname in AUTH_PAGES:
        return access_denied("You are already logged in.")

    if pathname in ADMIN_PAGES or pathname == "/logs":
        return _admin_page(pathname, admin)

    if pathname in ANALYST_PAGES:
        return _analyst_page(pathname, search, analyst)

    # Unknown address: reload, which brings the user back to their start page.
    fallback_id = "fallback-admin-redirect" if admin else "fallback-analyst-redirect"
    return dcc.Location(id=fallback_id, refresh=True)


# --------------------------------------------------
# RUN APPLICATION
# --------------------------------------------------

if __name__ == "__main__":
    app.run(
        host="127.0.0.1",
        port=8050,
        debug=False,
    )
