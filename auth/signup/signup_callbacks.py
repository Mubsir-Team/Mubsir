from dash import Input, Output, State, no_update

from auth.signup.signup_service import register_user


REQUIREMENTS = ("length", "uppercase", "lowercase", "number", "special")


def register_signup_callbacks(app):
    """Register signup and password-strength callbacks."""

    @app.callback(
        Output("signup-message", "children"),
        Output("signup-message", "className"),
        Input("signup-btn", "n_clicks"),
        State("signup-first-name", "value"),
        State("signup-middle-name", "value"),
        State("signup-last-name", "value"),
        State("signup-email", "value"),
        State("signup-password", "value"),
        State("signup-confirm-password", "value"),
        prevent_initial_call=True,
        running=[
            (Output("signup-btn", "disabled"), True, False),
            (Output("signup-btn", "children"), "Creating account…", "Create Account"),
        ],
    )
    def register_user_callback(
        n,
        first_name,
        middle_name,
        last_name,
        email,
        password,
        confirm_password,
    ):
        if not n:
            return no_update, no_update

        message = register_user(
            first_name=first_name,
            middle_name=middle_name,
            last_name=last_name,
            email=email,
            password=password,
            confirm_password=confirm_password,
        )

        ok = message.startswith("Registration submitted successfully")
        return message, f"auth-message {'success' if ok else 'error'}"

    # Runs in the browser: typing a password sends nothing to the server. The
    # server checks every requirement again when the form is submitted.
    app.clientside_callback(
        r"""
        function(password) {
            const p = password || "";
            const n = Array.from(p).length;
            const checks = [
                n >= 12,
                /\p{Lu}/u.test(p),
                /\p{Ll}/u.test(p),
                /\p{Nd}/u.test(p),
                /[!-\/:-@\[-`{-~]/.test(p),
            ];
            const score = checks.filter(Boolean).length;
            const level = score <= 1 ? "Weak" : score === 2 ? "Fair" : score <= 4 ? "Good" : "Strong";
            const color = {Weak: "#dc3545", Fair: "#e9c46a", Good: "#2a9d8f", Strong: "#198754"}[level];
            return [
                {width: (n ? score * 20 : 0) + "%", backgroundColor: color},
                n ? level + " (" + score + "/5)" : "Enter a password to check its strength.",
                n + " / 64",
                "password-character-count " + (n >= 12 ? "valid" : "invalid"),
                ...checks.map(ok => ok ? "✓" : "○"),
                ...checks.map(ok => "password-requirement" + (ok ? " met" : "")),
            ];
        }
        """,
        Output("password-strength-bar", "style"),
        Output("password-strength-text", "children"),
        Output("password-character-count", "children"),
        Output("password-character-count", "className"),
        *[Output(f"password-{name}-check", "children") for name in REQUIREMENTS],
        *[Output(f"password-{name}-row", "className") for name in REQUIREMENTS],
        Input("signup-password", "value"),
    )
