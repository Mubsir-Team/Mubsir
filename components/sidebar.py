
from dash import html, dcc
from flask import session


def sidebar(pathname=None):

    role = session.get("role")

    if role == "Administrator":
        links = [
            dcc.Link(
                [html.Span("▦"), "Overview"],
                href="/admin",
                className="nav-link",
                id="nav-admin-overview",
            ),
            dcc.Link(
                [html.Span("♙"), "User Management"],
                href="/admin/users",
                className="nav-link",
                id="nav-admin-users",
            ),
            dcc.Link(
                [html.Span("◎"), "Insider Management"],
                href="/admin/insiders",
                className="nav-link",
                id="nav-admin-insiders",
            ),
            dcc.Link(
                [html.Span("▤"), "Audit Logs"],
                href="/admin/logs",
                className="nav-link",
                id="nav-admin-logs",
            ),
        ]

    else:
        links = [
            dcc.Link(
                [html.Span("▦"), "Dashboard"],
                href="/dashboard",
                className="nav-link",
                id="nav-dashboard",
            ),
            dcc.Link(
                [html.Span("!"), "Alerts"],
                href="/alerts",
                className="nav-link",
                id="nav-alerts",
            ),
            dcc.Link(
                [html.Span("◎"), "User Investigation"],
                href="/investigation",
                className="nav-link",
                id="nav-investigation",
            ),
        ]

    # mark the page that is open ("/" is the Dashboard)
    current = "/dashboard" if pathname == "/" else pathname
    for link in links:
        if link.href == current:
            link.className = "nav-link active"

    return html.Aside(
        [
            dcc.Location(
                id="sidebar-location",
                refresh=False,
            ),

            html.Div(
                html.Img(
                    src="/assets/mubsir_logo.png",
                    className="sidebar-logo",
                ),
                className="brand",
            ),

            html.Nav(
                links,
                className="nav",
            ),

            html.Div(
                [
                    html.Div(
                        session.get("username", ""),
                        className="user-name",
                    ),
                    html.Div(
                        role or "",
                        className="user-role",
                    ),
                    html.Button(
                        "Logout",
                        id="logout-btn",
                        n_clicks=0,
                        className="logout-btn",
                    ),
                ],
                className="sidebar-footer",
            ),
        ],
        className="sidebar",
    )
