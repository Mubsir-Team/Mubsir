"""Alert Details: the alert and what drove its risk score. The behaviour of the employee over time is on the User
Investigation page."""
from dash import dcc, html

from components.alert_context import alert_context_card
from components.help_card import card_title, help_button
from database.mubsir_evidence import family_of
from pages.analyst.alerts.details.service import get_alert, get_alert_view
from pages.analyst.wording import _VOLUME, _channel_of, period, plural, points, reason_kind, today_is_unusual

_NOT_FOUND = [
    html.H1("Alert not found", className="page-title"),
    dcc.Link("← Back to alerts", href="/alerts", className="table-action"),
]


def action_bar(alert, headline=None):
    """Shared alert context card, refreshed when the review status changes."""
    return alert_context_card(alert, "details")


def _help(title_, what, read, now):
    """The "?" of this page: how to read the card first, then the short facts of this alert."""
    return help_button(title_, what, now, read, now_label="In this alert", now_last=True)


_SPAN = {5: "one week", 10: "two weeks", 20: "four weeks", 30: "six weeks"}


def _reason_text(feature, value):
    """One stored reason as a single short sentence."""
    kind, base, w, v = reason_kind(feature, value)
    n, channel = int(v or 0), _channel_of(base)
    over = f"over {_SPAN.get(w, plural(w, 'working day'))}" if w else "on the alert day"
    within = f"in {period(w)}" if w else "on the alert day"
    of_days = f"{n} of {w} working days" if w else plural(n, "working day")

    if kind == "volume":
        unit = _VOLUME.get(base, ("Activity", "actions"))[1]
        amount = f"{int(v):,} {unit}" if v is not None else unit[0].upper() + unit[1:]
        return f"{amount} {within}"

    return {
        "run": f"{plural(n, 'unusual working day')} in a row {within}",
        "build_up": f"Unusual activity built up {over}",
        "together": f"Several channels unusual together on {plural(n, 'day')} {within}",
        "moving": f"Activity moved between channels {over}",
        "today": f"{channel} {'higher than' if today_is_unusual(base, v) else 'within'} normal on the alert day",
        "active_days": f"{channel} on {of_days}",
        "multi_days": f"Several channels used on {of_days}",
        "combined": f"Combined e-mail, USB and web use {over}",
        "channel_count": f"{plural(n, 'channel')} used on the alert day",
        "active_today": f"{channel} {'used' if v else 'not used'} on the alert day",
    }[kind]


_LED = {"volume": "the amount of activity", "accumulation": "unusual activity building up over time",
        "rotation": "activity moving between channels", "use": "how often the channels were used",
        "today": "the alert day compared with this employee's normal level"}


def _reason_row(feature, value, r, first):
    kind = "raises" if r["raises"] else "lowers"
    return html.Div(
        [html.Div(_reason_text(feature, value), className="dtl-reason-text"),
         html.Div([html.Div(r["strength"], className=f"dtl-strength {kind}"),
                   html.Div(html.Div(className=f"dtl-fill {kind}", style={"width": f"{max(6, r['share']):.0f}%"}), className="dtl-track")],
                  className="dtl-reason-bar")],
        className="dtl-reason" + (" first" if first else ""))


def _why_card(alert, view):
    """The stored reasons of the risk score: first those that raise it, then those that lower it."""
    # Each stored reason is paired with its prepared row (same order: both skip reasons without a contribution).
    stored = [reason for reason in (alert["reasons"] or []) if reason.get("contribution") is not None]
    pairs = list(zip(stored, view["reasons"]))

    body = []
    for raises, heading, kind in ((True, "▲ Raises the risk score", "raises"), (False, "▼ Lowers the risk score", "lowers")):
        group = [(reason, row) for reason, row in pairs if row["raises"] == raises]
        if not group:
            continue
        body.append(html.Div([html.Div(heading, className=f"dtl-strength {kind}"), html.Div()],
                             className="dtl-reason-head" + (" next" if body else "")))
        for index, (reason, row) in enumerate(group):
            body.append(_reason_row(reason.get("feature"), reason.get("value"), row, first=index == 0))

    raising = [reason for reason, row in pairs if row["raises"]]
    strongest = max(raising, key=lambda reason: reason["contribution"]) if raising else None
    help_ = _help(
        "What drove the risk score?", "The strongest reasons the model used for this alert's risk score.",
        [("Red", "This reason raised the risk score."),
         ("Green", "This reason lowered it. It does not cancel the red ones."),
         ("Strong, Moderate, Slight", "How strong the reason is next to the strongest one in this alert. It is not a percentage or a probability."),
         ("Longer bar", "A stronger effect on the score."),
         ("Not proof", "The reasons explain the score. They do not prove that data was stolen.")],
        [f"Mainly about {_LED[family_of(strongest.get('feature'))]}: {_sentence(strongest)}."] if strongest else [])
    score = html.Span(["Risk score ", html.Strong(points(float(alert["risk_score"])), className="dtl-score"), " of 100"], className="muted small")
    return html.Div(
        [card_title("What drove the risk score?", help_, score),
         html.Div(body, className="dtl-reasons") if body else html.Div("No reason is stored.", className="muted")],
        className="panel dtl-card")


def _sentence(reason):
    """The reason inside a sentence; a name such as USB keeps its capitals."""
    text = _reason_text(reason.get("feature"), reason.get("value"))
    return text if text[:2].isupper() else text[0].lower() + text[1:]


def alert_details_page(alert_id):
    alert = get_alert(alert_id)
    if alert is None:
        return _NOT_FOUND

    view = get_alert_view(alert)

    return [
        dcc.Store(id="alert-detail-id", data=alert["alert_id"]),
        dcc.Link("← Back to alerts", href="/alerts", className="table-action dtl-back"),
        html.Div(action_bar(alert, view["headline"]), id="alert-action-bar"),
        html.Div(id="alert-action-message", className="analyst-validation-message", role="alert"),
        _why_card(alert, view),
    ]
