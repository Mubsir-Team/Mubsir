"""The small "?" in the corner of a card. It opens a mini page about the data shown in that card.

Plain HTML (<details>) and CSS (assets/css/components/help_card.css): no callback and no script. A click on the dark
background or on × closes it."""
from dash import html


def help_button(title, what, now=(), read=(), todo=None, now_label="Here", now_last=False):
    """Build the "?" of one card.

    what:      one sentence about the card.
    now:       sentences about the data shown now (empty ones are skipped), under `now_label`.
    read:      [(term, meaning)] shown under "How to read it".
    todo:      optional advice shown under "What to do".
    now_last:  show the sentences about the data after "How to read it" instead of before it.
    """
    now = [sentence for sentence in now if sentence]
    body = [html.Div(title, className="help-title", role="heading", **{"aria-level": "2"}), html.P(what, className="help-what")]

    facts = None
    if now:
        facts = html.Div(
            [html.Div(now_label, className="help-label"), html.Ul([html.Li(s) for s in now], className="help-now")],
            className="help-picture",
        )

    if facts and not now_last:
        body.append(facts)
    if read:
        terms = []
        for term, meaning in read:
            terms += [html.Dt(term), html.Dd(meaning)]
        body.append(html.Div("How to read it", className="help-label"))
        body.append(html.Dl(terms, className="help-read"))
    if facts and now_last:
        body.append(facts)
    if todo:
        body.append(html.Div([html.Div("What to do", className="help-label"), html.P(todo)], className="help-next"))
    return html.Details(
        [html.Summary(html.Span("?", className="help-mark"), className="help-summary", title="Explain this card",
                      **{"aria-label": f"Explain: {title}"}),
         html.Div(body, className="help-page")],
        className="help-card")


def card_title(text, help_=None, extra=None):
    """Title of a panel with its "?" in the corner."""
    return html.Div([html.H3(text), html.Div([extra, help_], className="title-actions")], className="card-title")
