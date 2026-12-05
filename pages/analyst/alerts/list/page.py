"""Layout of the Alerts list."""
from dash import dcc, html

from components.help_card import card_title
from components.visuals import priority_chip, segments, status_chip
from pages.analyst.alerts.list.service import ALERT_SEARCH_MAX_LENGTH, PAGE_SIZE, get_alert_counts, get_alerts
from pages.analyst.wording import STATUS_TEXT, plural, points, tone

_HEAD = ("Alert", "Employee", "Risk Score", "Priority", "Main reason", "Channels", "Activity day", "Status", "")


def alert_table(result):
    if not result["rows"]:
        employee = result.get("no_alert")
        if employee:
            user, highest = employee
            return html.Div([f"{user} has no alerts. Highest score: {points(highest)}. ",
                             dcc.Link("Open in User Investigation →", href=f"/investigation?user={user}", className="table-action")],
                            className="empty")
        return html.Div("No alerts match these filters.", className="empty")
    rows = [html.Tr([html.Td(r["alert_id"], className="strong"), html.Td(r["user"]), html.Td(
                         html.Span(
                             [html.I(), f"{float(r['score']):.1f}"],
                             className=f"risk {tone(r['score'])}",
                             title=f"Risk score: {float(r['score']):.1f} of 100",
                         )
                     ),
                     html.Td(priority_chip(r["priority"])), html.Td(r["reason"]), html.Td(", ".join(r["channels"]) or "—"),
                     html.Td(f"{r['day']:%d %b %Y}"), html.Td(status_chip(r["status"])),
                     html.Td(dcc.Link("Open →", href=f"/alerts?alert={r['alert_id']}", className="table-action"), className="right")])
            for r in result["rows"]]
    first = (result["page"] - 1) * PAGE_SIZE + 1
    return [
        html.Div(html.Table([html.Thead(html.Tr([html.Th(h) for h in _HEAD])), html.Tbody(rows)], className="data-table tight"),
                 className="table-wrap"),
        html.Div(f"{first}–{first + len(rows) - 1} of {plural(result['total'], 'alert')} · page {result['page']} of {result['pages']}",
                 className="muted small pager-text"),
    ]


def _figure(name, value, split=None, kind=""):
    """One key figure, in the look of the dashboard cards.

    split: (critical, high). When given, the Critical / High bar and its legend are shown under the number.
    kind: "bad" colours the number red.
    """
    bar = None
    if split:
        critical, high = split
        bar = segments([("Critical", critical, "bad"), ("High", high, "warn")])
    return html.Div([card_title(name), html.Div(value, className="kpi-value"), bar], className=f"panel kpi {kind}".strip())


def _figures(counts):
    """The three cards above the table. counts: {(status, priority): number of alerts}."""
    def split(status):
        return counts.get((status, "Critical"), 0), counts.get((status, "High"), 0)

    new, under_review, reviewed = split("New"), split("Under Review"), split("Reviewed")
    return html.Div(
        [
            _figure("New alerts", sum(new), new, kind="bad" if new[0] else ""),
            _figure("Under review", sum(under_review), under_review),
            _figure("Reviewed", sum(reviewed)),          # a number only: no Critical / High split
        ],
        className="kpi-grid three",
    )


def alerts_page():
    result = get_alerts()
    option = lambda values, first: [{"label": first, "value": "All"}] + [{"label": STATUS_TEXT.get(v, v), "value": v} for v in values]

    return [
        html.H1("Alerts", className="page-title"),
        _figures(get_alert_counts()),
        html.Div(
            [
                card_title("Alerts"),
                html.Div(
                    [
                        dcc.Input(
                            id="user-search",
                            placeholder="Search employee or alert ID...",
                            className="field compact",
                            debounce=True,
                            maxLength=ALERT_SEARCH_MAX_LENGTH,
                            autoComplete="off",
                        ),
                        dcc.Dropdown(options=option(("New", "Under Review", "Reviewed"), "All statuses"), value="All",
                                     id="status-filter", clearable=False),
                        dcc.Dropdown(options=option(("Critical", "High"), "All priorities"), value="All", id="priority-filter", clearable=False),
                    ],
                    className="filters",
                ),
                html.Div(id="alert-filter-message", className="analyst-validation-message", role="alert"),
                dcc.Store(id="alerts-page", data=1),
                html.Div(alert_table(result), id="alert-list"),
                html.Div([html.Button("← Previous", id="alerts-prev", n_clicks=0, className="small-btn ghost"),
                          html.Button("Next →", id="alerts-next", n_clicks=0, className="small-btn ghost")], className="pager"),
            ],
            className="panel",
        ),
    ]
