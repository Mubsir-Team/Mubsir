from dash import html

from auth.auth_layout import auth_field, auth_footer, auth_message, auth_page


def login_page():
    return auth_page(
        "Welcome to Mubsir",
        "Sign in to access the security analytics workspace.",
        [
            auth_field("Username", "username", autoComplete="username"),
            auth_field("Password", "password", type="password", autoComplete="current-password"),
            auth_message("auth-message"),
            html.Button("Sign in", id="login-btn", className="primary-btn", n_clicks=0),
            auth_footer("Don't have an account?", "Sign up", "/signup"),
        ],
    )
