from dash import Input, Output, State, no_update
from flask import session

from auth.tfa.tfa_service import verify_user_totp
from pages.admin.audit_logs.audit_logs_service import safe_log_action


def register_tfa_callbacks(app):
    """Register MFA verification and authenticated-session callbacks."""

    @app.callback(
        Output("auth-message", "children", allow_duplicate=True),
        Output("url", "pathname", allow_duplicate=True),
        Input("mfa-btn", "n_clicks"),
        State("mfa-code", "value"),
        prevent_initial_call=True,
        running=[
            (Output("mfa-btn", "disabled"), True, False),
            (Output("mfa-btn", "children"), "Verifying…", "Verify"),
        ],
    )
    def verify_mfa(n, code):
        if not n:
            return no_update, no_update

        user_id = session.get("pending_user_id")

        if not user_id or not session.get("mfa_pending"):
            session.clear()
            return "Session expired. Please sign in again.", "/login"

        result = verify_user_totp(user_id, code)

        if result["status"] == "success":
            authenticated_user = {
                "user_id": session.get("pending_user_id"),
                "username": session.get("pending_username"),
                "full_name": session.get("pending_full_name"),
                "role": session.get("pending_role"),
            }

            session.clear()
            session.permanent = True
            session.update({
                "logged_in": True,
                **authenticated_user,
            })

            safe_log_action(
                user_id=session.get("user_id"),
                action="LOGIN_SUCCESS",
                entity_id=session.get("user_id"),
                description="Signed in with password and MFA code.",
            )

            if session["role"] == "Administrator":
                return no_update, "/admin"

            return no_update, "/dashboard"

        safe_log_action(
            user_id=None,
            action="MFA_FAILED",
            entity_id=user_id,
            description="The password was correct, the MFA code was not accepted.",
        )

        return result["message"], no_update
