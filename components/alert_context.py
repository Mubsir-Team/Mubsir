"""Shared alert context card for the Analyst alert-review workflow."""
import pandas as pd
from dash import dcc, html
from components.visuals import priority_chip, status_chip
from pages.analyst.wording import tone

def alert_context_card(alert, stage):
    """Render the same alert summary and stage-appropriate actions on workflow pages."""
    alert_id = str(alert.get("alert_id") or alert.get("alert") or "")
    user_id = str(alert.get("user_id") or alert.get("user") or "")
    status = str(alert.get("status") or "New")
    priority = str(alert.get("priority") or "High")
    score = float(alert.get("risk_score", alert.get("score", 0)) or 0)
    day = pd.Timestamp(alert.get("day"))
    full_name = alert.get("full_name")

    if stage == "details":
        if status == "New":
            primary = html.Button("Start review", id="alert-start-btn", n_clicks=0, className="primary-btn")
        elif status == "Under Review":
            primary = dcc.Link("Go to assessment", href=f"/alerts?alert={alert_id}&view=assessment", className="primary-btn")
        else:
            primary = dcc.Link("View outcome", href=f"/alerts?alert={alert_id}&view=assessment", className="primary-btn")
        secondary = dcc.Link("Investigate →", href=f"/investigation?user={user_id}&alert={alert_id}", className="small-btn ghost")
    elif stage == "assessment":
        primary = html.Button("Start assessment", id="assessment-start-review-btn", n_clicks=0, className="primary-btn") if status == "New" else None
        secondary = dcc.Link("Investigate →", href=f"/investigation?user={user_id}&alert={alert_id}", className="small-btn ghost")
    else:
        primary = dcc.Link("Go to assessment →", href=f"/alerts?alert={alert_id}&view=assessment", className="primary-btn")
        secondary = None

    name = html.Span([html.Strong(str(full_name)), f" ({user_id})"] if full_name else html.Strong(user_id), className="dtl-name")
    score_display = html.Span(["Risk score ", html.Strong(f"{score:.1f}")], className=f"alert-context-score risk {tone(score)}")
    actions = [item for item in (primary, secondary) if item is not None]

    return html.Div(
        [html.Span(alert_id, className="dtl-id"), status_chip(status), score_display, priority_chip(priority),
         name, html.Span(f"Activity day {day:%d %b %Y}", className="dtl-date"),
         html.Div(actions, className="alert-action-buttons") if actions else None],
        className="panel dtl-bar alert-context-card",
    )
