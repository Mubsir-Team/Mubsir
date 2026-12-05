from dash import html


def metric_card(label, value, icon, cls="blue"):
    return html.Div(
        [
            html.Div(label, className="metric-label"),
            html.Div(
                [
                    html.Div(str(value), className="metric-value"),
                    html.Div(icon, className=f"metric-icon {cls}"),
                ],
                className="metric-row",
            ),
        ],
        className="metric-card",
    )