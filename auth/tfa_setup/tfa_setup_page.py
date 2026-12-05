from dash import html

from auth.auth_layout import auth_field, auth_footer, auth_message, auth_page


def mfa_setup_page():
    return auth_page(
        "Set Up Two-Factor Authentication",
        "Confirm your account, then connect your authenticator app.",
        [
            auth_field("Username", "mfa-setup-username", autoComplete="username"),
            auth_field("Password", "mfa-setup-password", type="password", autoComplete="current-password"),
            auth_message("mfa-credentials-message"),
            html.Button("Continue", id="mfa-setup-continue", className="primary-btn", n_clicks=0),

            # QR code and first code, filled after the account is confirmed.
            html.Div(id="mfa-setup-content", className="auth-setup"),

            auth_footer("", "Back to sign in", "/login"),
        ],
    )
