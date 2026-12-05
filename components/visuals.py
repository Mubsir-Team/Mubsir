"""Small visual blocks of the analyst pages, drawn with HTML and CSS (assets/css/components/visuals.css)."""
from dash import html

from database.mubsir_evidence import CHANNEL_COLORS, CRITICAL, HIGH, SUSPICIOUS
from pages.analyst.wording import PRIORITY_TEXT, STATUS_TEXT, level, points, tone


def chip(text, kind="", title=None):
    return html.Span(text, className=f"chip {kind}".strip(), title=title)


def status_chip(status):
    return html.Span(STATUS_TEXT.get(status, status), className="review-status " + str(status).lower().replace(" ", "-"))


def priority_chip(priority):
    """Critical or High: the two priorities of an alert."""
    return html.Span(priority, className="priority-badge " + str(priority).lower(), title=PRIORITY_TEXT.get(priority))


def risk_score(score):
    """The risk score in the colour of its situation."""
    return html.Span([html.I(), points(score)], className=f"risk {tone(score)}", title=f"{level(score)}: {points(score)} of 100")


def gauge(score):
    """Suspicion level on the scale of the detection system."""
    zones = (("normal", SUSPICIOUS), ("suspicious", HIGH - SUSPICIOUS), ("high", CRITICAL - HIGH), ("critical", 100 - CRITICAL))
    return html.Div(
        [html.Div([html.Div(className=f"zone {name}", style={"width": f"{w:.2f}%"}) for name, w in zones]
                  + [html.Div(className="marker", style={"left": f"{min(max(score, 0), 100):.1f}%"})], className="gauge"),
         html.Div([html.Span("Normal", style={"left": "30%"}), html.Span("Suspicious", style={"left": "72.5%"}),
                   html.Span("High", style={"left": "92.5%"})], className="gauge-labels")])


def share_bar(shares, label=True):
    """Where the activity above normal came from."""
    if not shares:
        return html.Span("No activity above normal", className="muted small")
    return html.Div(
        [html.Div([html.Div(style={"width": f"{p:.1f}%", "background": CHANNEL_COLORS[n]}) for n, p in shares], className="share-bar"),
         html.Div([html.Span([html.I(style={"background": CHANNEL_COLORS[n]}), f"{n} {p:.0f}%"]) for n, p in shares if p >= 0.5],
                  className="share-legend") if label else None],
        title=" · ".join(f"{n} {p:.0f}%" for n, p in shares))


def change(points):
    """Change of the suspicion level against 5 working days before. Red = it went up."""
    if points is None:
        return html.Span("—", className="muted")
    if abs(points) < 0.05:
        return html.Span("steady", className="muted")
    return html.Span(f"{'▲' if points > 0 else '▼'} {abs(points):.1f}", className="up" if points > 0 else "down",
                     title="Change against 5 working days before")


def meter(label, value, share, kind="", note=None):
    """One horizontal bar with its label."""
    return html.Div(
        [html.Div([html.Span(label), html.Strong(value)], className="meter-head"),
         html.Div(html.Div(className=f"fill {kind}", style={"width": f"{min(max(share, 0), 100):.1f}%"}), className="track"),
         html.Div(note, className="muted small") if note else None],
        className="meter")


def segments(parts):
    """One bar split in labelled parts: [(label, number, kind)]."""
    total = sum(n for _, n, _ in parts) or 1
    return html.Div(
        [html.Div([html.Div(className=f"seg {k}", style={"width": f"{100 * n / total:.2f}%"}) for _, n, k in parts if n], className="segments"),
         html.Div([html.Span([html.I(className=f"seg {k}"), f"{n} {label}"]) for label, n, k in parts], className="share-legend")])


def limit_bar(label, color, value, limit, note):
    """The busiest day of a channel against the employee's normal limit."""
    top = max(value, limit or 0, 1) * 1.08
    over = limit is not None and value > limit
    return html.Div(
        [html.Div([html.Span([html.I(style={"background": color}), label]), html.Strong(f"{value}", className="over" if over else "")], className="meter-head"),
         html.Div([html.Div(className="fill", style={"width": f"{100 * value / top:.1f}%", "background": color}),
                   html.Div(className="limit", style={"left": f"{100 * limit / top:.1f}%"}, title=f"Normal limit: {int(limit)}")
                   if limit is not None else None], className="track tall"),
         html.Div(note, className="muted small")],
        className="meter")


def reason_rows(rows):
    """Why the score is what it is: red raises it, green lowers it."""
    if not rows:
        return html.Div("No reason is stored.", className="muted")
    body = [html.Div([html.Span("Reason"), html.Span("Effect on the risk score")], className="factor-row factor-head")]
    for r in rows:
        kind = "raises" if r["raises"] else "lowers"
        body.append(html.Div(
            [html.Div([html.Div(r["title"], className="factor-sentence"), html.Div(r["detail"], className="muted small")]),
             html.Div([html.Div(html.Div(className=f"factor-bar-fill {kind}", style={"width": f"{max(6, r['share']):.0f}%"}), className="factor-bar"),
                       html.Span(f"{r['strength']} · {kind} risk", className=f"factor-tag {kind}")])],
            className="factor-row"))
    return html.Div(body, className="factor-rows")
