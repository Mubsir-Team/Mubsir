"""Embedded Assessment Notes view (not a Sidebar navigation destination)."""

from dash import dcc, html
import pandas as pd

from components.alert_context import alert_context_card
from components.help_card import card_title, help_button
from input_validation import MAX_ANALYST_NOTE_LENGTH
from pages.analyst.alerts.assessment.service import get_assessment_alert


def assessment_content(alert):
    """Build the appropriate assessment state for the alert's current status."""
    status = str(alert["status"])
    help_ = help_button(
        "Outcome", "The result of the review. Both the outcome and the note are required. A completed review cannot be reopened.",
        read=[("Confirmed exfiltration", "Evidence outside Mubsir proves that data left. A high suspicion level alone is not proof."),
              ("Benign activity", "The activity is real and has a work reason."),
              ("False positive", "The alert is a mistake."),
              ("Analyst note", "What you checked, what you found, and who confirmed it.")])

    if status == "New":
        return html.Div(
            [
                card_title("Outcome", help_),
                html.P("Start the assessment using the button above.", className="muted small"),
            ],
            className="panel",
        )

    if status == "Under Review":
        return html.Div(
            [
                card_title("Outcome", help_),
                html.Div(
                    [
                        html.Label("Assessment", className="detail-label"),
                        dcc.RadioItems(
                            id="review-assessment",
                            options=[
                                {"label": "Confirmed exfiltration", "value": "Confirmed Exfiltration"},
                                {"label": "Benign activity", "value": "Benign Activity"},
                                {"label": "False positive", "value": "False Positive"},
                            ],
                            className="review-options",
                        ),
                    ],
                    className="review-field",
                ),
                html.Div(
                    [
                        html.Label("Analyst note", className="detail-label"),
                        dcc.Textarea(
                            id="review-note",
                            maxLength=MAX_ANALYST_NOTE_LENGTH,
                            placeholder="Add investigation notes...",
                            className="review-note",
                        ),
                        html.Div(
                            [
                                html.Span(
                                    id="analyst-note-counter",
                                    children=f"0 / {MAX_ANALYST_NOTE_LENGTH}",
                                ),
                            ],
                            className="analyst-note-counter",
                        ),
                    ],
                    className="review-field",
                ),
                html.Button(
                    "Complete assessment",
                    id="complete-review-btn",
                    n_clicks=0,
                    className="primary-btn",
                ),
            ],
            className="panel",
        )

    def display_value(value):
        return "—" if pd.isna(value) else str(value)

    def display_time(value):
        return "—" if pd.isna(value) else f"{pd.Timestamp(value):%d %b %Y, %H:%M}"

    return html.Div(
        [
            card_title("Outcome", help_),
            html.Div(
                [
                    html.Div(
                        [html.Span("Assessment", className="detail-label"), html.Strong(display_value(alert["assessment"]))],
                        className="detail-item",
                    ),
                    html.Div(
                        [html.Span("Reviewed by", className="detail-label"), html.Strong(display_value(alert["reviewed_by"]))],
                        className="detail-item",
                    ),
                    html.Div(
                        [html.Span("Started at", className="detail-label"), html.Strong(display_time(alert["started_at"]))],
                        className="detail-item",
                    ),
                    html.Div(
                        [html.Span("Completed at", className="detail-label"), html.Strong(display_time(alert["reviewed_at"]))],
                        className="detail-item",
                    ),
                ],
                className="detail-grid",
            ),
            html.Div(
                [
                    html.Span("Analyst note", className="detail-label"),
                    html.P(display_value(alert["analyst_note"]), className="review-record-note"),
                ],
                className="review-record",
            ),
        ],
        className="panel",
    )


def assessment_page(alert_id):
    alert = get_assessment_alert(alert_id)
    if alert is None:
        return [
            html.H1("Alert not found", className="page-title"),
            dcc.Link("← Back to alerts", href="/alerts", className="table-action"),
        ]

    safe_alert_id = str(alert["alert_id"])
    return [
        dcc.Link("← Back to alert details", href=f"/alerts?alert={safe_alert_id}", className="table-action"),
        html.H1("Assessment", className="page-title"),
        html.Div(alert_context_card(alert, "assessment"), id="assessment-context-bar"),
        dcc.Store(id="assessment-alert-id", data=safe_alert_id),
        html.Div(
            "Mubsir has limitations, and its risk scores should be interpreted as "
            "indicators of potential insider activity, not definitive proof.",
            className="assessment-evidence-note",
            role="note",
        ),
        html.Div(id="assessment-feedback", className="analyst-validation-message", role="alert"),
        html.Div(assessment_content(alert), id="assessment-content"),
    ]
