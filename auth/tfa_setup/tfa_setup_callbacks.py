import base64
import io

import qrcode
from dash import Input, Output, State, html, dcc, no_update
from flask import session

from auth.tfa_setup.tfa_setup_service import (
    verify_mfa_setup_credentials,
    activate_mfa_setup,
)
from auth.login.login_audit import log_refused_login
from pages.admin.audit_logs.audit_logs_service import safe_log_action

ERROR = "auth-message error"
SUCCESS = "auth-message success"


def register_tfa_setup_callbacks(app):
    """Register callbacks for setting up and activating MFA."""

    @app.callback(
        Output("mfa-credentials-message", "children"),
        Output("mfa-credentials-message", "className"),
        Output("mfa-setup-content", "children"),
        Input("mfa-setup-continue", "n_clicks"),
        State("mfa-setup-username", "value"),
        State("mfa-setup-password", "value"),
        prevent_initial_call=True,
        running=[
            (Output("mfa-setup-continue", "disabled"), True, False),
            (Output("mfa-setup-continue", "children"), "Checking…", "Continue"),
        ],
    )
    def prepare_mfa_setup(n, username, password):
        if not n:
            return no_update, no_update, no_update

        pending_user_id = session.get("pending_user_id")

        if not session.get("mfa_pending") or not pending_user_id:
            session.clear()
            return "Session expired. Please sign in again.", ERROR, no_update

        result = verify_mfa_setup_credentials(
            username,
            password,
            pending_user_id,
        )

        # A wrong password here counts for the lock, so it is recorded like any other.
        if result.get("refused"):
            log_refused_login(result["refused"], "authenticator setup page")

        if result["status"] == "locked":
            return result["message"], ERROR, no_update

        if result["status"] != "success":
            return (
                result.get(
                    "message",
                    "Unable to verify account credentials.",
                ),
                ERROR,
                no_update,
            )

        qr = qrcode.make(result["provisioning_uri"])
        buffer = io.BytesIO()
        qr.save(buffer, format="PNG")
        qr_base64 = base64.b64encode(buffer.getvalue()).decode("utf-8")

        session["pending_mfa_status"] = "PENDING_SETUP"

        setup_content = html.Div(
            [
                html.H3("Scan the QR code", className="auth-step-title"),
                html.P(
                    "Use Google Authenticator or Microsoft Authenticator.",
                    className="muted auth-subtitle",
                ),
                html.Img(
                    src=f"data:image/png;base64,{qr_base64}",
                    alt="QR code for the authenticator app",
                    className="auth-qr",
                ),
                html.Div("Or enter this key in the app", className="auth-label auth-label-center"),
                html.Code(result["secret"], className="auth-secret"),
                html.Label("6-digit code from the app", htmlFor="mfa-setup-code", className="auth-label"),
                dcc.Input(
                    id="mfa-setup-code",
                    placeholder="123456",
                    maxLength=6,
                    type="text",
                    inputMode="numeric",
                    autoComplete="one-time-code",
                    className="field auth-code",
                ),
                html.Button(
                    "Verify & Activate",
                    id="mfa-setup-btn",
                    className="primary-btn",
                    n_clicks=0,
                ),
                html.Div(
                    id="mfa-setup-message",
                    className="auth-message",
                ),
            ]
        )

        return result["message"], SUCCESS, setup_content

    @app.callback(
        Output("mfa-setup-message", "children"),
        Output("url", "pathname", allow_duplicate=True),
        Input("mfa-setup-btn", "n_clicks"),
        State("mfa-setup-code", "value"),
        prevent_initial_call=True,
        running=[(Output("mfa-setup-btn", "disabled"), True, False)],
    )
    def activate_new_mfa(n, code):
        if not n:
            return no_update, no_update

        user_id = session.get("pending_user_id")

        if (
            not user_id
            or not session.get("mfa_pending")
            or session.get("pending_mfa_status") != "PENDING_SETUP"
        ):
            session.clear()
            return "Session expired. Please sign in again.", "/login"

        result = activate_mfa_setup(user_id, code)

        if result["status"] != "success":
            safe_log_action(
                user_id=None,
                action="MFA_SETUP_FAILED",
                entity_id=user_id,
                description="The first code of the authenticator app was not accepted.",
            )
            return result["message"], no_update

        session["pending_mfa_status"] = "ENABLED"

        safe_log_action(
            user_id=None,
            action="MFA_SETUP_COMPLETED",
            entity_id=user_id,
            description="The authenticator app was set up and activated.",
        )

        return (
            result["message"]
            + " Please verify your authenticator code to complete login.",
            "/tfa",
        )
