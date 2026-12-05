from dash import html

from auth.auth_layout import auth_field, auth_footer, auth_message, auth_page


REQUIREMENTS = (
    ("length", "At least 12 characters"),
    ("uppercase", "Uppercase letter"),
    ("lowercase", "Lowercase letter"),
    ("number", "Number"),
    ("special", "Special character"),
)


def password_feedback():
    return html.Div(
        [
            html.Div(
                html.Div(id="password-strength-bar", className="password-strength-bar"),
                className="password-strength-track",
            ),
            html.Div(
                [
                    html.Span(id="password-strength-text", className="password-strength-text"),
                    html.Span("0 / 64", id="password-character-count", className="password-character-count"),
                ],
                className="password-character-info",
            ),
            html.Div(
                [
                    html.Div(
                        [
                            html.Span("○", id=f"password-{name}-check", className="password-requirement-mark"),
                            html.Span(text),
                        ],
                        id=f"password-{name}-row",
                        className="password-requirement",
                    )
                    for name, text in REQUIREMENTS
                ],
                className="password-requirements",
            ),
        ],
        className="password-feedback",
    )


def signup_page():
    return auth_page(
        "Create Your Account",
        "An administrator reviews every registration request.",
        [
            html.Div(
                [
                    auth_field("First name", "signup-first-name", maxLength=25),
                    auth_field("Last name", "signup-last-name", maxLength=25),
                ],
                className="auth-row",
            ),
            auth_field("Middle name (optional)", "signup-middle-name", maxLength=25),
            auth_field("Work email", "signup-email", type="email", maxLength=254, autoComplete="email"),
            html.Div(
                [
                    auth_field("Password", "signup-password", type="password", maxLength=64, autoComplete="new-password"),
                    auth_field("Confirm password", "signup-confirm-password", type="password", maxLength=64,
                               autoComplete="new-password"),
                ],
                className="auth-row",
            ),
            password_feedback(),
            auth_message("signup-message"),
            html.Button("Create Account", id="signup-btn", className="primary-btn", n_clicks=0),
            auth_footer("Already have an account?", "Sign in", "/login"),
        ],
        wide=True,
    )
