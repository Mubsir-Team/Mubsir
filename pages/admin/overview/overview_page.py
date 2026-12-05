from dash import dcc, html
import plotly.graph_objects as go

from pages.analyst.wording import tone
from pages.admin.overview.overview_service import (
    get_admin_summary,
    get_alerts_per_week,
    get_recent_alert_records,
)


def metric(title, value, color=None):
    return html.Div(
        [
            html.P(title, className="overview-metric-label"),
            html.H3(
                f"{value:,}",
                className="overview-metric-value",
                style={"color": color} if color else {}
            ),
        ],
        className="overview-metric-card"
    )


def overview_stat(label, value, status="total"):
    return html.Div(
        [
            html.Span(label),
            html.Strong(f"{value:,}"),
        ],
        className=f"overview-stat-item {status}"
    )


def overview_info_section(title, stats):
    return html.Div(
        [
            html.H3(title),
            html.Div(stats, className="overview-stat-list"),
        ],
        className="overview-info-section"
    )


def recent_alerts_table():
    alert_records = get_recent_alert_records()
    rows = []

    for alert in alert_records:
        rows.append(
            html.Div(
                [
                    html.Div(
                        str(alert.get("alert_id") or "—"),
                        className="alert-cell",
                    ),
                    html.Div(
                        str(alert.get("user_id") or "—"),
                        className="alert-cell",
                    ),
                    html.Div(
                        str(alert.get("timestamp") or "—"),
                        className="alert-cell",
                    ),
                    html.Div(
                        html.Span(
                            f"{alert['risk_score']:.1f}",
                            className=f"risk {tone(alert['risk_score'])}"
                        ),
                        className="alert-cell",
                    ),
                    html.Div(
                        html.Span(
                            str(alert.get("classification") or "—"),
                            className="overview-class "
                            + str(alert.get("classification") or "").lower().replace(" ", "-")
                        ),
                        className="alert-cell",
                    ),
                    html.Div(
                        html.Span(
                            str(alert.get("alert_status") or "—"),
                            className="review-status "
                            + str(alert.get("alert_status") or "").lower().replace(" ", "-")
                        ),
                        className="alert-cell",
                    ),
                    html.Div(
                        str(alert.get("reviewed_by") or "—"),
                        className="alert-cell",
                    ),
                ],
                className="alert-table-row",
            )
        )

    return html.Div(
        [
            html.Div(
                [
                    html.Div("Alert ID", className="alert-table-heading"),
                    html.Div("Employee", className="alert-table-heading"),
                    html.Div("Timestamp", className="alert-table-heading"),
                    html.Div("Risk Score", className="alert-table-heading"),
                    html.Div("Classification", className="alert-table-heading"),
                    html.Div("Review Status", className="alert-table-heading"),
                    html.Div("Reviewed By", className="alert-table-heading"),
                ],
                className="alert-table-header",
            ),
            html.Div(
                rows if rows else [
                    html.Div(
                        "No recent alerts found.",
                        className="alert-empty-state",
                    )
                ],
                className="alert-table-body",
            ),
        ],
        id="admin-recent-alerts",
        className="alert-table recent-alerts-table",
    )


def mubsir_section():
    """MUBSIR: alerts per week."""
    w = get_alerts_per_week()
    fig = go.Figure()

    if not w.empty:
        fig.add_bar(
            x=w["week"],
            y=w["alerts"],
            marker_color="#087EAD",
            hovertemplate="week of %{x|%d %b %Y}: %{y} alert(s)<extra></extra>"
        )

    fig.update_layout(
        height=220,
        margin=dict(l=10, r=10, t=10, b=10),
        plot_bgcolor="white",
        paper_bgcolor="white",
        yaxis=dict(gridcolor="#EEF3F6", tickformat="d")
    )

    return html.Section(
        [
            html.Div(
                [
                    html.H3("Alerts per week"),
                    dcc.Graph(
                        figure=fig,
                        config={"displayModeBar": False},
                        style={"height": "220px"}
                    )
                ],
                className="panel"
            ),
        ],
        className="overview-section",
    )


def overview_page():
    summary = get_admin_summary()

    return html.Div(
        [
            html.Div(
                [
                    html.H1(
                        "System Overview",
                        className="page-title",
                    ),
                    html.P(
                        "Security monitoring and system activity overview.",
                        className="muted",
                    ),
                ],
                className="overview-header",
            ),

            html.Section(
                [
                    html.H2(
                        "Security Alerts",
                        className="overview-section-title",
                    ),
                    html.Div(
                        [
                            metric("Total Alerts", summary["total_alerts"]),
                            metric("Critical", summary["critical_alerts"], "#D94B4B"),
                            metric("New Alerts", summary["new_alerts"]),
                            metric("Under Review", summary["under_review"]),
                            metric("Reviewed", summary["reviewed"]),
                        ],
                        className="overview-alerts-grid",
                    ),
                ],
                className="overview-section",
            ),

            html.Section(
                [
                    html.Div(
                        [
                            overview_info_section(
                                "System Accounts",
                                [
                                    overview_stat("Total Accounts", summary["total_users"], "total"),
                                    overview_stat("Active Accounts", summary["active_users"], "active"),
                                    overview_stat("Inactive Accounts", summary["inactive_users"], "inactive"),
                                ],
                            ),

                            overview_info_section(
                                "Employee Monitoring",
                                [
                                    overview_stat("Employees in directory", summary["total_employees"], "total"),
                                    overview_stat("Monitored by the model", summary["model_employees"], "total"),
                                    overview_stat("Active Employees", summary["active_employees"], "active"),
                                    overview_stat("Inactive Employees", summary["inactive_employees"], "inactive"),
                                ],
                            ),
                        ],
                        className="overview-info-panel",
                    ),
                ],
                className="overview-section",
            ),

            dcc.Loading(
                html.Div(
                    html.P("Loading alerts…", className="muted"),
                    id="overview-detection",
                    className="page-loading",
                ),
                type="dot",
            ),

            html.Section(
                [
                    html.H2(
                        "Latest Security Alerts",
                        className="overview-section-title",
                    ),
                    recent_alerts_table(),
                ],
                className="panel overview-table-panel",
            ),
        ],
        className="admin-page overview-page",
    )
