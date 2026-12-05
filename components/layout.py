from dash import html
from components.sidebar import sidebar

ANALYST_PAGES = ("/", "/dashboard", "/alerts", "/investigation")


def shell(content, pathname=None):
    """pathname marks the open page in the sidebar. The analyst styles never reach the admin pages."""
    return html.Div(
        [
            sidebar(pathname),
            html.Main(
                content,
                className="main-content",
            ),
        ],
        className="analyst" if pathname in ANALYST_PAGES else None,
    )
