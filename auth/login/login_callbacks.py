from dash import Input, Output, State, no_update
from flask import session

from auth.login.login_audit import log_refused_login
from auth.login.login_service import authenticate_user
from pages.admin.audit_logs.audit_logs_service import safe_log_action


def register_login_callbacks(app):
    """Register login and logout callbacks."""

    @app.callback(
        Output("auth-message", "children"),
        Output("url", "pathname", allow_duplicate=True),
        Input("login-btn", "n_clicks"),
        State("username", "value"),
        State("password", "value"),
        prevent_initial_call=True,
        # A second click while the first is answered would count as a second attempt.
        running=[
            (Output("login-btn", "disabled"), True, False),
            (Output("login-btn", "children"), "Signing in…", "Sign in"),
        ],
    )
    def login(n, username, password):
        if not n:
            return no_update, no_update

        result = authenticate_user(username, password)

        if result["status"] == "locked":
            log_refused_login(result)
            return result["message"], no_update

        if result["status"] != "success":
            log_refused_login(result)

            attempts_left = result.get("attempts_left")
            if attempts_left is not None:
                message = (
                    f"{result['message']} "
                    f"Attempts remaining: {attempts_left} of 5."
                )
                return message, no_update

            return result["message"], no_update

        # Start a new pending MFA session after successful password authentication.
        session.clear()
        session.permanent = True
        session["mfa_pending"] = True
        session["pending_user_id"] = result["user_id"]
        session["pending_username"] = result["username"]
        session["pending_full_name"] = result["full_name"]
        session["pending_role"] = result["role"]
        session["pending_mfa_status"] = result["mfa_status"]

        if result["mfa_status"] in ("RESET_REQUIRED", "PENDING_SETUP"):
            return no_update, "/setup"

        return no_update, "/tfa"

    @app.callback(
        Output("url", "pathname", allow_duplicate=True),
        Input("logout-btn", "n_clicks"),
        prevent_initial_call=True,
    )
    def logout(n):
        if n:
            user_id = session.get("user_id")

            # An expired session has no user: there is nobody to record.
            if user_id is not None:
                safe_log_action(
                    user_id=user_id,
                    action="LOGOUT",
                    entity_id=user_id,
                    description="Signed out.",
                )

            session.clear()
            return "/login"

        return no_update
