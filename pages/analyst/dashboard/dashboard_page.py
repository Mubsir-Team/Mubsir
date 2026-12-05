"""Layout of the Dashboard: the key figures, then how the risk moved, then whose score is rising and through which channels."""
from dash import dcc, html
import pandas as pd
import plotly.graph_objects as go

from components.cards import metric_card
from components.colors import DONUT, GRID, RED
from components.help_card import card_title, help_button
from components.mubsir_run_button import run_button_layout
from components.visuals import meter, risk_score
from database.mubsir_evidence import CHANNEL_COLORS, HIGH, SUSPICIOUS
from pages.analyst.dashboard.dashboard_service import (OCCASIONAL_MAX_DAYS, WARNING_ROWS,
                                                       get_dashboard_data, get_dashboard_date_range)
from pages.analyst.wording import plural, points

_GRAPH = {"displayModeBar": False, "responsive": True}


# Look of this page only, written here so that no other page changes.
_FONT, _NAVY, _INK, _MUTED, _RULE = "'Segoe UI', system-ui, sans-serif", "#073B63", "#173448", "#5F7A88", "1px solid #EAF0F3"
_PANEL = {"background": "#fff", "border": "1px solid #E1EAEF", "borderRadius": "14px", "boxShadow": "0 4px 14px rgba(7, 59, 99, .05)",
          "padding": "18px 20px", "margin": 0, "minWidth": 0, "boxSizing": "border-box", "fontFamily": _FONT, "fontSize": "13.5px", "color": _INK}
_HALVES = {"display": "grid", "gap": "18px", "marginBottom": "18px", "gridTemplateColumns": "repeat(auto-fit, minmax(min(100%, 300px), 1fr))"}
_NOTE = {"fontSize": "12.5px", "color": _MUTED}


def _styled(component, style):
    component.style = {**(getattr(component, "style", None) or {}), **style}
    return component


def _title(text, help_, extra=None):
    """card_title() of the shared components, in the look of this page."""
    head = card_title(text, help_, extra)
    _styled(head, {"display": "flex", "justifyContent": "space-between", "alignItems": "center", "gap": "10px", "margin": "0 0 6px", "padding": 0})
    _styled(head.children[0], {"fontSize": "16px", "lineHeight": "1.3", "fontWeight": 700, "color": _NAVY, "margin": 0})
    _styled(head.children[1], {"display": "flex", "alignItems": "center", "gap": "10px"})
    return head


def _kpi(label, value, icon, kind, color, note=None):
    """metric_card() of the shared components, in the look of this page."""
    card = metric_card(label, value, icon, kind)
    name, row = card.children
    _styled(card, {**_PANEL, "display": "flex", "flexDirection": "column", "justifyContent": "center", "minHeight": "122px", "padding": "14px 20px"})
    _styled(name, {"fontSize": "11.5px", "fontWeight": 700, "letterSpacing": ".06em", "textTransform": "uppercase", "color": "#6B8391", "margin": 0})
    _styled(row, {"display": "flex", "justifyContent": "space-between", "alignItems": "center", "margin": "10px 0 4px"})
    _styled(row.children[0], {"fontSize": "36px", "lineHeight": "1.2", "fontWeight": 700, "color": color, "margin": 0})
    back, ink = {"red": ("#FFEDED", "#D94B4B"), "orange": ("#FFF4E2", "#C98412")}[kind]
    _styled(row.children[1], {"width": "44px", "height": "44px", "borderRadius": "11px", "display": "grid", "placeItems": "center",
                              "fontSize": "13.5px", "background": back, "color": ink, "flex": "none"})
    if note:
        card.children.append(html.Div(note, style=_NOTE))
    return card


def _cards(d):
    top = d["highest"]
    who = None
    if top:
        who = f"{top['name']} ({top['user']})" if top["name"] else top["user"]
        who = f"{who} · {top['day']:%d %b %Y}"
    return html.Div(
        [_kpi("New Alert", d["waiting"], "!", "red", "#B42318"),
         _kpi("Highest risk score", points(top["score"]) if top else "—", "▲", "orange", _NAVY,
              who or "Nobody was analysed in this period.")],
        style=_HALVES)


_HIGH_COLOR, _SUSPICIOUS_COLOR, _NORMAL_COLOR = DONUT
# bottom to top: the levels of the risk score
_LEVELS = (("Normal", "normal", _NORMAL_COLOR), ("Suspicious", "suspicious", _SUSPICIOUS_COLOR), ("High Risk", "high", _HIGH_COLOR))


def _timeline(d, run_day):
    """Day by day: the share of the analysed employees at each risk level (each bar is 100%). A day on which few
    employees worked is faded. The star is only for Run Today."""
    t = d["daily"].copy()
    fig = go.Figure()
    weekend = False
    if len(t):
        weekend = any(pd.Timestamp(x).dayofweek >= 5 for x in t["day"])
        t["normal"] = t["scored"] - t["high"] - t["suspicious"]
        few = ["<br><b>Few employees worked this day</b>" if p else "" for p in t["partial"]]
        opacity = [0.35 if p else 1.0 for p in t["partial"]]
        for name, column, color in _LEVELS:
            share = 100 * t[column] / t["scored"]
            fig.add_bar(x=t["day"], y=share, name=name, marker=dict(color=color, opacity=opacity, line=dict(width=0)),
                        # the highest score of this level that day, not of the whole day
                        customdata=list(zip(t[column].astype(int), t["scored"].astype(int),
                                            ["—" if pd.isna(v) else points(v) for v in t[f"{column}_top"]], few)),
                        hovertemplate=f"%{{x|%d %b %Y}}<br>{name}: %{{customdata[0]}} of %{{customdata[1]}} employees (%{{y:.1f}}%)"
                                      f"<br>Highest {name} score %{{customdata[2]}}%{{customdata[3]}}<extra></extra>")
        star = t[(t["day"] == run_day) & (t["raised"] > 0)] if run_day is not None else t.iloc[:0]
        if len(star):
            fig.add_scatter(x=star["day"], y=[100] * len(star), mode="markers+text", cliponaxis=False, showlegend=False,
                            marker=dict(symbol="star", size=20, color=RED, line=dict(color="white", width=1)),
                            text=[plural(int(n), "new alert") for n in star["raised"]], textposition="top center",
                            textfont=dict(size=12, color=RED), hovertemplate="Run Today: %{text}<extra></extra>")
    fig.update_layout(
        barmode="stack", bargap=0.15, height=340, margin=dict(l=10, r=10, t=36, b=10), plot_bgcolor="white", paper_bgcolor="white",
        hovermode="closest", font=dict(color="#4F6774", family=_FONT, size=12),
        legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="left", x=0, traceorder="reversed", font=dict(size=12)),
        yaxis=dict(title="Employees analysed (%)", range=[0, 100], dtick=25, ticksuffix="%", gridcolor=GRID, zeroline=False),
        xaxis=dict(showgrid=False, type="date", tickformat="%d %b", tickangle=0,
                   tickvals=list(t["day"])[::(len(t) - 1) // 11 + 1] if len(t) else None,
                   rangebreaks=[] if weekend else [dict(bounds=["sat", "mon"])]))
    return fig


def _timeline_panel(d, run_day):
    return html.Div(
        [_title("Daily Employee Risk Distribution",
                    help_button(
                        "Daily Employee Risk Distribution",
                        "Each bar is 100% of the employees analysed that day, split by the level of their risk score.",
                        [],
                        [
                            ("Normal", f"Risk score up to {SUSPICIOUS:g}."),
                            ("Suspicious", f"Above {SUSPICIOUS:g}, up to {HIGH:g}."),
                            ("High Risk", f"Above {HIGH:g}."),
                            ("Faded bar", "A day on which few employees worked, such as a holiday."),
                            ("Star", "New alerts from Run Today."),
                        ],
                    ),
                    html.Span(f"{d['start']:%d %b} – {d['end']:%d %b %Y}", style=_NOTE)),
         html.Div("Share of the analysed employees at each risk level, day by day", style=_NOTE),
         dcc.Graph(figure=_timeline(d, run_day), config=_GRAPH, style={"height": "340px"})],
        className="panel", style={**_PANEL, "flex": "2 1 440px"})


def _distribution(counts):
    colors = {"Never High": _NORMAL_COLOR, "Sometimes High": _SUSPICIOUS_COLOR, "Frequently High": _HIGH_COLOR}
    # the number of each level is in the legend, so it is not repeated under the donut
    labels = [f"{name}: {n}" for name, n in counts.items()]
    fig = go.Figure(go.Pie(labels=labels, values=list(counts.values()), hole=0.62, sort=False, textinfo="none",
                           marker=dict(colors=[colors[k] for k in counts]), hovertemplate="%{label} employees<extra></extra>"))
    fig.update_layout(height=280, margin=dict(l=2, r=2, t=20, b=40), paper_bgcolor="rgba(0,0,0,0)", font=dict(family=_FONT, color=_INK),
                      legend=dict(orientation="h", yanchor="top", y=-0.05, xanchor="center", x=0.5, font=dict(size=12)))
    return fig


def _distribution_panel(d):
    counts = d["exposure"]
    first, last = d["exposure_span"]
    period = f" · {first:%d %b} – {last:%d %b %Y}" if first is not None else ""
    return html.Div(
        [_title("Employee Risk Exposure", help_button(
            "Employee Risk Exposure",
            "Each employee once, by the number of days the risk score was High Risk (above "
            f"{HIGH:g}) over the whole monitoring period. It does not change with the dates above.",
            [],
            [("Never High", "No day at High Risk."),
             ("Sometimes High", f"1 to {OCCASIONAL_MAX_DAYS} days at High Risk."),
             ("Frequently High", f"{OCCASIONAL_MAX_DAYS + 1} days or more at High Risk.")])),
         html.Div(plural(sum(counts.values()), "employee") + period, style=_NOTE),
         dcc.Graph(figure=_distribution(counts), config=_GRAPH, style={"height": "280px"})],
        className="panel", style={**_PANEL, "flex": "1 1 220px"})


def _channel_meter(label, value, share, channel):
    """meter() of the shared components, in the look of this page."""
    m = meter(label, value, share, f"c-{channel.lower()}")
    head, track = m.children[:2]
    _styled(m, {"padding": "14px 0", "margin": 0})
    _styled(head, {"display": "flex", "justifyContent": "space-between", "gap": "10px", "margin": 0})
    _styled(head.children[1], {"color": _NAVY, "fontWeight": 700})
    _styled(track, {"height": "9px", "background": "#EDF2F5", "borderRadius": "5px", "marginTop": "8px", "overflow": "hidden"})
    _styled(track.children, {"height": "100%", "borderRadius": "5px", "background": CHANNEL_COLORS[channel]})
    return m


def _channels_panel(d):
    names = {"Email": "External e-mail", "USB": "Copies to USB", "Web": "Web uploads"}
    # the three bars together are 100%: each channel's part of all the channel crossings of the period
    every = sum(c["employees"] for c in d["channels"])
    share = lambda c: 100 * c["employees"] / every if every else 0
    return html.Div(
        [_title("Where unusual activity goes",
                help_button("Where unusual activity goes",
                            "Employees who went above their own normal limit on at least one working day of the selected period, by "
                            "the way data can leave. The three bars together are 100%.",
                            [f"{names[c['channel']]}: {plural(c['employees'], 'employee')} ({share(c):.0f}%)." for c in d["channels"]],
                            [("Normal limit", "A high but still normal day for that employee, from the employee's own history."),
                             ("100%", "All three channels together in the selected period; it follows the dates above. An employee "
                                      "above the limit on two channels counts in both.")])),
         html.Div([_channel_meter(names[c["channel"]], f"{plural(c['employees'], 'employee')} ({share(c):.0f}%)", share(c), c["channel"])
                   for c in d["channels"]]),
         html.Div("Employees above their own normal limit on at least one day of the period", style=_NOTE)],
        className="panel", style=_PANEL)


_CELL = {"padding": "12px 0", "border": "none", "borderTop": _RULE, "textAlign": "left", "fontSize": "13.5px", "background": "none"}
_HEAD = {"padding": "4px 0 8px", "border": "none", "textAlign": "left", "fontSize": "12px", "fontWeight": 400, "color": _MUTED,
         "background": "none", "textTransform": "none", "letterSpacing": "normal"}


def _case_rows(cases):
    return [html.Tr([html.Td(c["user"], className="strong", style={**_CELL, "fontWeight": 700, "color": _NAVY}),
                     html.Td(risk_score(c["score"]), style=_CELL), html.Td(f"{c['day']:%d %b %Y}", style=_CELL),
                     html.Td(dcc.Link("Open →", href=f"/investigation?user={c['user']}",
                                      className="table-action", style={"color": "#087EAD", "fontWeight": 600, "whiteSpace": "nowrap"}),
                             className="right", style={**_CELL, "textAlign": "right"})])
            for c in cases]


def _table(head, rows, empty):
    body = rows or [html.Tr(html.Td(empty, colSpan=len(head), className="empty"))]
    widths = ("35%", "31%", "auto", "70px")
    return html.Div(html.Table([html.Thead(html.Tr([html.Th(h, style={**_HEAD, "width": w}) for h, w in zip(head, widths)])), html.Tbody(body)],
                               className="data-table tight",
                               style={"width": "100%", "minWidth": 0, "tableLayout": "fixed", "borderCollapse": "collapse"}), className="table-wrap")


def _rising_panel(d):
    return html.Div(
        [_title("Early warning", help_button(
            "Early warning", f"Up to {WARNING_ROWS} employees who reached the Suspicious band (above {SUSPICIOUS:g}, up to "
            f"{HIGH:g}) in the selected period but never High Risk, and who have no open alert: close to an alert but "
            "not there yet. Their highest score in the period, and its day.",
            [f"{c['user']}: {points(c['score'])} on {c['day']:%d %b %Y}." for c in d["rising"]]
            or ["Nobody came close to an alert in this period."],
            todo=f"Look at {d['rising'][0]['user']} before it becomes an alert." if d["rising"] else None)),
         _table(("Employee", "Highest score", "Day", ""), _case_rows(d["rising"]), "Nobody came close to an alert in this period.")],
        className="panel", style=_PANEL)


def build_dashboard_content(start_date=None, end_date=None, run_day=None):
    d = get_dashboard_data(start_date, end_date)
    return html.Div([
        _cards(d),
        html.Div([_timeline_panel(d, run_day), _distribution_panel(d)], style={"display": "flex", "flexWrap": "wrap", "gap": "18px", "marginBottom": "18px"}),
        html.Div([_rising_panel(d), _channels_panel(d)], style=_HALVES),
    ])


def dashboard_page():
    start_date, end_date, latest_date = get_dashboard_date_range()
    picker = dict(display_format="YYYY-MM-DD", max_date_allowed=latest_date, first_day_of_week=6)

    return [
        html.Div(
            [
                html.H1("Dashboard", className="page-title"),
                run_button_layout(),
                html.Div(
                    [
                        html.Label("Activity from", className="muted"),
                        dcc.DatePickerSingle(id="dashboard-start-date", date=start_date, placeholder="Start date", **picker),
                        html.Span("to", className="muted"),
                        dcc.DatePickerSingle(id="dashboard-end-date", date=end_date, placeholder="End date", **picker),
                    ],
                    className="date-range",
                ),
            ],
            className="page-header",
        ),
        html.Div(id="dashboard-validation-message", className="analyst-validation-message", role="alert"),
        # Filled by refresh_on_dates as soon as the page is shown.
        dcc.Loading(html.Div(id="dashboard-content", className="page-loading"), type="dot"),
    ]
