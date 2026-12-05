"""Layout of User Investigation.

One employee over 5, 10 or 20 working days, in four cards:

    Risk Timeline                     the model's risk score of each day
    Channel Activity                  one small bar chart per channel, with the employee's own limit
    Cumulative Behavioral Deviations  activity above the usual level, added up over the window
    Channel Switching                 unusual activity moving to a new channel the next day

The numbers come from investigation_service.get_investigation_data; this module only builds components and figures.
"""
from urllib.parse import parse_qs

from dash import dcc, html
import numpy as np
import pandas as pd
import plotly.io as pio

from components.alert_context import alert_context_card
from components.colors import AMBER, BLUE, GRID, LABEL, NAVY, RED
from components.help_card import card_title, help_button
from database.behaviour_data_access import MIN_OWN_LOW_DAYS
from database.mubsir_evidence import CHANNELS, HIGH, SUSPICIOUS
from pages.analyst.investigation.investigation_service import (
    ALLOWED_WINDOWS,
    anchor_day,
    get_alert_anchor,
    get_investigation_data,
    get_investigation_employees,
)
from pages.analyst.investigation.risk_levels import RISK_LEVEL_FILTERS
from pages.analyst.wording import CHANNEL_ITEMS, join, plural, points, title

DEFAULT_WINDOW = 10

_GRAPH_CONFIG = {"displayModeBar": False, "responsive": True}

# The next step of the review, by alert status (the button in the alert bar).
_NEXT_STEP = {"New": "Go to assessment →", "Under Review": "Continue review →", "Reviewed": "View outcome →"}

# Line colours of the Channel Switching card.
_STAY_LINE = "#DCE6EB"
_MOVE_LINE = "#B7C8D3"
_LANE_LABEL = "#16323F"
_NOTE = {"fontSize": "12px", "color": LABEL, "padding": "4px 2px 0"}


# =================================================================================================== page
def context_bar(anchor, user):
    """Keep the originating alert's shared context card visible during investigation."""
    if not anchor:
        return []
    alert_card = alert_context_card(
        {"alert_id": anchor["alert"], "user_id": anchor["user"], "full_name": anchor.get("full_name"),
         "day": anchor["day"], "risk_score": anchor["risk_score"], "status": anchor["status"],
         "priority": anchor["priority"]},
        "investigation",
    )
    back_link = dcc.Link(
        f"← Back to {anchor['alert']}",
        href=f"/alerts?alert={anchor['alert']}",
        className="table-action dtl-back",
    )
    warning = None
    if anchor["user"] != user:
        warning = html.Div(
            f"The alert belongs to {anchor['user']}; the selected employee is {user}.",
            className="panel dtl-bar invest-warning",
        )
    return [back_link, alert_card, warning]


def _selected_user(users, requested, anchor):
    """The employee to show: the one in the URL, else the alert's employee, else the first one."""
    if requested in users:
        return requested
    if anchor and anchor["user"] in users:
        return anchor["user"]
    return users[0] if users else ""


def investigation_page(search=""):
    """The whole page. `search` is the URL query string, e.g. "?user=LCW0047&alert=ALT-0031"."""
    # One read gives the Employee list and the risk level of each employee.
    users, risk_levels = get_investigation_employees()
    params = parse_qs((search or "").lstrip("?"))
    requested = params.get("user", [users[0] if users else ""])[0]
    anchor = get_alert_anchor(params.get("alert", [None])[0])
    selected = _selected_user(users, requested, anchor)

    risk_picker = html.Div([
        html.Label("Risk Level"),
        dcc.Dropdown(
            options=[{"label": level, "value": level} for level in RISK_LEVEL_FILTERS],
            value="All users",
            id="invest-risk-level",
            clearable=False,
        ),
    ])
    employee_picker = html.Div([
        html.Label("Employee"),
        dcc.Dropdown(
            options=[{"label": user, "value": user} for user in users],
            value=selected,
            id="invest-user",
            clearable=False,
        ),
    ])
    window_picker = html.Div([
        html.Label("Analysis window (working days)"),
        dcc.RadioItems(
            options=[{"label": f"{n} days", "value": n} for n in ALLOWED_WINDOWS],
            value=DEFAULT_WINDOW,
            id="time-range",
            inline=True,
            className="ui-window",
        ),
    ])

    return [
        dcc.Store(id="invest-anchor", data=anchor),
        # Reuse this snapshot for filter interactions instead of querying the DB
        # every time the employee or analysis window changes.
        dcc.Store(id="invest-risk-levels", data=risk_levels),
        # What the cards currently show; the callback skips identical rebuilds.
        dcc.Store(id="invest-rendered", data={"user": selected or "", "window": DEFAULT_WINDOW}),
        html.Div(context_bar(anchor, selected), id="invest-bar"),
        html.H1("User Investigation", className="page-title"),
        html.Div([risk_picker, employee_picker, window_picker], className="invest-controls ui-controls panel"),
        html.Div(id="invest-validation-message", className="analyst-validation-message", role="alert"),
        html.Div(id="invest-content", children=build_investigation(selected, DEFAULT_WINDOW, anchor_day(anchor, selected))),
    ]


def build_investigation(user, window, end=None):
    """The four cards for one employee and window (also re-built by the callback when a filter changes)."""
    data = get_investigation_data(user, window, end)
    if data is None:
        return html.Div("No activity found for this employee or window.", className="empty")

    data["x"] = [f"{day:%d %b}" for day in data["days"]["day"]]          # axis labels
    data["long"] = [f"{day:%a %d %b}" for day in data["days"]["day"]]    # hover labels

    right_column = html.Div([_cumulative_card(data), _switching_card(data)], className="ui-right")
    note = [html.Div(data["note"], style={**_NOTE, "marginBottom": "12px"})] if data["note"] else []
    return html.Div([
        *note,
        _risk_card(data),
        html.Div([_activity_card(data), right_column], className="ui-grid"),
    ])


# =================================================================================================== shared look
# The cards build plain Plotly figure dicts ({"data": [...], "layout": {...}}) instead of graph_objects
# Figures. A Figure re-validates itself on every add_*/update_* call, which was most of this page's server
# time. The dicts hold exactly what the Figure produced (checked chart by chart), default template
# included, so the charts look the same.
_TEMPLATE = pio.templates[pio.templates.default].to_plotly_json()


def _figure(height, left=34, top=8):
    """An empty figure in the style of these cards."""
    return {
        "data": [],
        "layout": {
            "template": _TEMPLATE,
            "height": height,
            "margin": dict(l=left, r=12, t=top, b=24),
            "plot_bgcolor": "white",
            "paper_bgcolor": "white",
            "showlegend": False,
            "font": dict(color=LABEL, size=11),
            "bargap": 0.4,
            "hoverlabel": dict(bgcolor="white", bordercolor="#CFDDE4", font=dict(color=NAVY)),
            "xaxis": {},
            "yaxis": dict(gridcolor=GRID, zeroline=False, fixedrange=True),
        },
    }


def _add_trace(fig, kind, **trace):
    fig["data"].append({"type": kind, **trace})


def _hline(fig, y, color, dash, text, position, size):
    """A level line across the whole chart, labelled above the line at the "top left" or "top right"."""
    left = position == "top left"
    fig["layout"].setdefault("shapes", []).append(
        {"type": "line", "xref": "x domain", "x0": 0, "x1": 1, "yref": "y", "y0": y, "y1": y,
         "line": {"color": color, "dash": dash, "width": 1}})
    fig["layout"].setdefault("annotations", []).append(
        {"text": text, "showarrow": False, "font": {"color": color, "size": size},
         "xref": "x domain", "x": 0 if left else 1, "xanchor": "left" if left else "right",
         "yref": "y", "y": y, "yanchor": "bottom"})


def _days_axis(fig, data, step=2):
    """Working days only, ordered oldest to newest and labelled consistently across the selected window."""
    fig["layout"]["xaxis"].update(
        type="category",
        categoryorder="array",
        categoryarray=data["x"],
        # Half a day of space on each side: on the line charts the first date
        # otherwise sits against the y-axis. Every card now uses the same
        # spacing as the bar charts, so dates line up across the cards.
        range=[-0.5, len(data["x"]) - 0.5],
        showgrid=False,
        fixedrange=True,
        tickmode="array",
        tickvals=data["x"][::step],
        tickfont=dict(size=10.5),
    )


def _graph(fig):
    return dcc.Graph(figure=fig, config=_GRAPH_CONFIG, style={"height": f"{fig['layout']['height']}px"})


def _help(name, what, now, read):
    """The "?" of a card: how to read it first, then the facts about this employee."""
    return help_button(name, what, now, read, now_label="This employee", now_last=True)


def _card(name, help_, body, extra=None, kind=""):
    return html.Div([card_title(name, help_, extra), *body], className=f"panel ui-card {kind}".strip())


def _short_day(day):
    return f"{day:%d %b}"


# =================================================================================================== Risk Timeline
def _score_level(score):
    """CSS class of a risk score: high, suspicious or normal."""
    if score is not None and score > HIGH:
        return "high"
    if score is not None and score > SUSPICIOUS:
        return "suspicious"
    return "normal"


def _risk_card(data):
    risk = data["days"]["risk_score"]

    fig = _figure(190)
    _add_trace(
        fig,
        "scatter",
        x=data["x"],
        y=risk,
        mode="lines+markers",
        line=dict(color=BLUE, width=2),
        marker=dict(size=6),
        customdata=[[day, "—" if pd.isna(score) else points(score)] for day, score in zip(data["long"], risk)],
        hovertemplate="%{customdata[0]}: %{customdata[1]}<extra></extra>",
    )
    for level, name, color in ((HIGH, "High risk", RED), (SUSPICIOUS, "Suspicious", AMBER)):
        _hline(fig, level, color, "dot", name, "top left", 10.5)
    fig["layout"]["yaxis"].update(range=[0, 102], dtick=20)
    _days_axis(fig, data)

    scored = risk.dropna()
    highest = scored.max() if len(scored) else None
    score_label = html.Span(
        ["High score ", html.Strong("—" if highest is None else points(highest), className=f"ui-score {_score_level(highest)}")],
        className="ui-high",
    )

    if len(scored):
        first_suspicious = data["days"].loc[risk > SUSPICIOUS, "day"].min()
        if pd.notna(first_suspicious):
            ending = f"first suspicious day {_short_day(first_suspicious)}."
        else:
            ending = "never suspicious."
        now = [f"From {points(scored.iloc[0])} to {points(scored.iloc[-1])}; {ending}"]
    else:
        now = ["No score in this window."]

    help_ = _help("Risk Timeline", "The model's risk score of each working day, 0 to 100.", now, [
        ("Blue line", "The risk score of each working day."),
        ("Dotted lines", "Mubsir's risk levels, the same for everyone."),
        ("Slow climb", "Small amounts adding up."),
        ("One jump", "Check that day in Channel Activity."),
    ])
    return _card("Risk Timeline", help_, [_graph(fig)], score_label)


# =================================================================================================== Channel Activity
def _channel_chart(data, name, count_column, color):
    """One channel: its daily counts, red above the employee's limit, with the usual level in the heading."""
    usual, limit = data["limits"][name]
    counts = data["days"][count_column].fillna(0).astype(int).to_numpy()

    fig = _figure(118, left=28, top=6)
    _add_trace(
        fig,
        "bar",
        x=data["x"],
        y=counts,
        marker=dict(color=[RED if limit is not None and count > limit else color for count in counts]),
        customdata=data["long"],
        hovertemplate="%{customdata}: %{y} " + CHANNEL_ITEMS[name][1] + "<extra></extra>",
    )
    if limit is not None:
        # Counts are whole numbers, so "above 6.15" is "above 6": the limit is shown rounded down, and the red columns
        # (count > limit) are exactly the columns above the line.
        shown = int(np.floor(limit))
        _hline(fig, shown, NAVY, "dot", f"Limit {shown}", "top right", 10)
    fig["layout"]["yaxis"].update(range=[0, max(counts.max(), limit or 0, 1) * 1.3], nticks=4)
    _days_axis(fig, data)

    usual_text = "No earlier use" if usual is None else f"Usually {usual:g}"
    channel_name = html.Div(
        [
            html.Span(className="ui-dot", style={"background": color}),
            html.Div([html.Strong(title(name)), html.Div(usual_text, className="ui-usual")]),
        ],
        className="ui-ch-name",
    )
    heading = html.Div([channel_name, html.Span(f"Total {counts.sum()}", className="ui-total")], className="ui-ch-head")
    return html.Div([heading, _graph(fig)], className="ui-ch")


def _days_above_limit(data):
    """["e-mails on 04 Apr", ...]: the days each channel went above the employee's limit."""
    found = []
    for name, count_column, *_ in CHANNELS:
        limit = data["limits"][name][1]
        if limit is None:
            continue
        counts = data["days"][count_column].fillna(0)
        days = [_short_day(day) for day, count in zip(data["days"]["day"], counts) if count > limit]
        if days:
            found.append(f"{title(name).lower()} on {join(days)}")
    return found


def _activity_card(data):
    above = _days_above_limit(data)
    now = ["Above the limit: " + join(above) + "." if above else "No day above the limit."]
    help_ = _help("Channel Activity", "Each channel has its own limit for this employee.", now, [
        ("Column", "How many on that working day."),
        ("Red column", "Above the limit."),
        ("Dotted line", "Limit: a busy but still normal day for this employee. 95% of the employee's days are at or "
                        "below it. It comes from the employee's own history and is rounded down to a whole number."),
        ("Usually", "A typical day when the channel is used (half of the days are below it), so it is lower than the "
                    "limit. Above Usually adds to Cumulative Behavioral Deviations; above the limit is red."),
    ])
    charts = [_channel_chart(data, name, count_column, color) for name, count_column, _, color in CHANNELS]
    return _card("Channel Activity", help_, charts)


# =================================================================================================== Cumulative
_CUMULATIVE = "Cumulative Behavioral Deviations"

_CUMULATIVE_READ = [
    ("Blue line", "Cumulative activity above the employee's usual level."),
    ("Dark point", "The day this window's total passed the usual level."),
    ("What is added", "Only what is above Usually in Channel Activity."),
    ("Dotted line", "Usual for this employee: 95% of their normal days build up less than this. "
                    "Passing it alone does not indicate suspicious behavior."),
    ("Gradual climb", "Small amounts accumulating over time — a potential Low-and-Slow pattern."),
    ("One steep jump", "May indicate an unusually busy day rather than gradual activity."),
]


def _cumulative_summary(data):
    """One sentence: when the total passed the usual level, where it ended and which channel added the most."""
    percent, crossed = data["pct"], data["cross"]
    if crossed is None:
        return f"Stayed below the usual level: {percent[-1]:.0f}%."

    added_by_channel = {name: data["days"][f"ex_{name}"].sum() for name, *_ in CHANNELS}
    top_channel = max(added_by_channel, key=added_by_channel.get)
    top_share = 100 * added_by_channel[top_channel] / sum(added_by_channel.values())
    return (f"Passed the usual level on {_short_day(data['days']['day'][crossed])} and reached {percent[-1]:.0f}%, "
            f"mostly from {top_channel} ({top_share:.0f}%).")


def _cumulative_card(data):
    percent, x, window = data["pct"], data["x"], data["w"]
    what = (f"Activity above this employee's usual level, accumulated over {window} working days "
            f"to identify potential Low-and-Slow patterns.")

    if percent is None:
        help_ = _help(_CUMULATIVE, what, [], _CUMULATIVE_READ)
        return _card(_CUMULATIVE, help_, [html.Div("The usual level is not available yet.", className="empty")], kind="ui-side")

    fig = _figure(190, left=40, top=22)
    added_each_day = [f"{step:.0f}" for step in np.diff(percent, prepend=0)]
    _add_trace(
        fig,
        "scatter",
        x=x,
        y=percent,
        mode="lines",
        line=dict(color=BLUE, width=2.2),
        fill="tozeroy",
        fillcolor="rgba(8, 126, 173, .08)",
        customdata=list(zip(data["long"], added_each_day)),
        hovertemplate="%{customdata[0]}: %{y:.0f}% of the usual level (+%{customdata[1]}%)<extra></extra>",
    )
    own = data["reference"] == "own"
    _hline(fig, 100, NAVY, "dash", "Usual for this employee" if own else "Usual for all employees", "top left", 10.5)

    crossed = data["cross"]
    if crossed is not None:
        _add_trace(
            fig,
            "scatter",
            x=[x[crossed]],
            y=[percent[crossed]],
            mode="markers+text",
            marker=dict(size=10, color=NAVY, line=dict(color="white", width=1.5)),
            text=[f"passed on {_short_day(data['days']['day'][crossed])}"],
            textposition="top center",
            textfont=dict(size=10.5, color=NAVY),
            hoverinfo="skip",
        )
    fig["layout"].setdefault("annotations", []).append(dict(
        x=x[-1],
        y=percent[-1],
        text=f"<b>{percent[-1]:.0f}%</b>",
        showarrow=False,
        yshift=12,
        xanchor="right",
        font=dict(color=NAVY, size=11.5),
    ))
    # Only the 100% line is labelled on the axis; the final total is the
    # label at the right end of the line. A label every 50% crowded the card.
    fig["layout"]["yaxis"].update(range=[0, max(percent.max(), 100) * 1.2], ticksuffix="%",
                                  tickmode="array", tickvals=[100])
    _days_axis(fig, data, 2 if window <= 10 else 5)

    help_ = _help(_CUMULATIVE, what, [_cumulative_summary(data)], _CUMULATIVE_READ)
    body = [_graph(fig)]
    if not own:
        body.append(html.Div(
            f"This employee has fewer than {MIN_OWN_LOW_DAYS} normal days, so the line shows the usual level of all "
            "employees.", style=_NOTE))
    return _card(_CUMULATIVE, help_, body, kind="ui-side")


# =================================================================================================== Channel Switching
def _switching_lines(data, names):
    """Line segments between consecutive days: (moves, stays), each as (x values, y values) with None between segments.

    A move links every channel unusual the day before to the channel that became unusual. A stay links a channel that
    is unusual two days in a row.
    """
    x, unusual, moved = data["x"], data["unusual"], data["moved"]
    moves, stays = ([], []), ([], [])
    for day in range(1, len(x)):
        for channel in range(len(names)):
            if moved[day, channel]:
                for source in np.flatnonzero(unusual[day - 1]):
                    moves[0].extend([x[day - 1], x[day], None])
                    moves[1].extend([names[source], names[channel], None])
            elif unusual[day, channel] and unusual[day - 1, channel]:
                stays[0].extend([x[day - 1], x[day], None])
                stays[1].extend([names[channel], names[channel], None])
    return moves, stays


def _switching_figure(data, names):
    x, unusual, moved = data["x"], data["unusual"], data["moved"]
    fig = _figure(170, left=48)

    # Register all dates in the window so the axis does not collapse to only days
    # that contain an unusual-channel point or a switching line.
    _add_trace(
        fig,
        "scatter",
        x=x,
        y=[names[0]] * len(x),
        mode="markers",
        marker=dict(size=0, opacity=0),
        hoverinfo="skip",
        showlegend=False,
    )
    moves, stays = _switching_lines(data, names)
    for (line_x, line_y), color in ((stays, _STAY_LINE), (moves, _MOVE_LINE)):
        _add_trace(fig, "scatter", x=line_x, y=line_y, mode="lines", line=dict(color=color, width=2), hoverinfo="skip")

    # One point per unusual day of each channel; a dark ring when the channel is new that day.
    for channel, (name, _, _, color) in enumerate(CHANNELS):
        days = np.flatnonzero(unusual[:, channel])
        is_move = [moved[day, channel] for day in days]
        _add_trace(
            fig,
            "scatter",
            x=[x[day] for day in days],
            y=[name] * len(days),
            mode="markers",
            marker=dict(
                size=13,
                color=color,
                line=dict(color=[NAVY if move else "white" for move in is_move],
                          width=[2.5 if move else 1.5 for move in is_move]),
            ),
            customdata=[f"{data['long'][day]}: " + (f"moved to {name}" if move else f"{name} above usual")
                        for day, move in zip(days, is_move)],
            hovertemplate="%{customdata}<extra></extra>",
        )

    fig["layout"]["yaxis"].update(
        type="category",
        categoryorder="array",
        categoryarray=names[::-1],
        range=[-0.6, 2.6],
        showgrid=True,
        tickfont=dict(size=12, color=_LANE_LABEL),
    )
    _days_axis(fig, data)
    return fig


def _switching_card(data):
    names = [name for name, *_ in CHANNELS]
    moves, usual_moves, moved = data["moves"], data["usual_moves"], data["moved"]

    chip_text = plural(moves, "move") + (f" · usually up to {usual_moves:.0f}" if usual_moves is not None else "")
    chip_kind = "over" if usual_moves is not None and moves > usual_moves else "ok"
    chip = html.Span(chip_text, className=f"ui-chip {chip_kind}")

    move_days = [
        f"{_short_day(data['days']['day'][day])} {', '.join(names[c] for c in np.flatnonzero(moved[day]))}"
        for day in range(len(data["x"])) if moved[day].any()
    ]
    summary = plural(moves, "move") + (": " + " · ".join(move_days) if move_days else "")
    help_ = _help("Channel Switching", "Unusual activity moving to a new channel the next day.", [summary], [
        ("Point", "A channel above the employee's usual level."),
        ("Ring", "A new channel that day."),
        ("Grey line", "Where it moved from."),
        ("Usually", "What normal days of all employees show."),
    ])

    # The chip sits next to the title, so this card builds its own title row instead of using card_title.
    heading = html.Div(
        [html.Div([html.H3("Channel Switching"), chip], className="ui-title"), html.Div(help_, className="title-actions")],
        className="card-title",
    )
    return html.Div([heading, _graph(_switching_figure(data, names))], className="panel ui-card ui-side")
