from dash import html

from auth.auth_layout import auth_field, auth_footer, auth_message, auth_page


def two_factor_authentication_page():
    return auth_page(
        "Two-Factor Authentication",
        "Enter the 6-digit code from your authenticator app.",
        [
            auth_field(
                "Authentication code",
                "mfa-code",
                "123456",
                className="field auth-code",
                maxLength=6,
                inputMode="numeric",
                autoComplete="one-time-code",
            ),
            auth_message("auth-message"),
            html.Button("Verify", id="mfa-btn", className="primary-btn", n_clicks=0),
            auth_footer("New phone, or no code?", "Set up the authenticator app", "/setup"),
        ],
    )
