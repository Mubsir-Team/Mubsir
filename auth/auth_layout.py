"""The frame and the fields shared by the sign-in, registration and MFA pages."""

from dash import dcc, html


def auth_page(title, subtitle, body, wide=False):
    return html.Div(
        html.Div(
            [
                html.Img(src="/assets/mubsir_logo.png", alt="Mubsir", className="login-logo"),
                html.H2(title),
                html.P(subtitle, className="muted auth-subtitle"),
                *body,
            ],
            className="login-card login-card-wide" if wide else "login-card",
        ),
        className="login-page",
    )


def auth_field(label, component_id, placeholder="", type="text", className="field", **props):
    return html.Div(
        [
            html.Label(label, htmlFor=component_id, className="auth-label"),
            dcc.Input(id=component_id, placeholder=placeholder, type=type, className=className, **props),
        ],
        className="auth-field",
    )


def auth_message(component_id):
    return html.Div(id=component_id, className="auth-message", role="status")


def auth_footer(text, link, href):
    return html.Div(
        [html.Span(f"{text} ") if text else None, dcc.Link(link, href=href, className="auth-link")],
        className="muted auth-footer",
    )
