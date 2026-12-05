"""Dash callbacks for the embedded Assessment Notes view."""

import logging

from dash import Input, Output, State, no_update
from flask import session

from database.data_access import is_analyst
from input_validation import (
    MAX_ANALYST_NOTE_LENGTH,
    validate_alert_id,
    validate_analyst_note,
    validate_choice,
)
from pages.admin.audit_logs.audit_logs_service import log_unauthorized
from components.alert_context import alert_context_card
from pages.analyst.alerts.assessment.page import assessment_content
from pages.analyst.alerts.assessment.service import (
    ALLOWED_ASSESSMENTS,
    complete_assessment,
    get_assessment_alert,
    start_assessment,
)

logger = logging.getLogger(__name__)


def register_assessment_callbacks(app):
    @app.callback(
        Output("assessment-content", "children"),
        Output("assessment-context-bar", "children"),
        Output("assessment-feedback", "children"),
        Output("assessment-feedback", "className"),
        Input("assessment-start-review-btn", "n_clicks"),
        State("assessment-alert-id", "data"),
        prevent_initial_call=True,
    )
    def start_review(n_clicks, alert_id):
        if not n_clicks:
            return no_update, no_update, no_update, no_update

        if not is_analyst():
            log_unauthorized("/alerts", "Tried to change an alert review.")
            return no_update, no_update, "Unauthorized access. Analyst privileges are required.", "analyst-validation-message error"

        if not alert_id or not validate_alert_id(str(alert_id)):
            return no_update, no_update, "The alert identifier is missing or invalid.", "analyst-validation-message error"

        user_id = session.get("user_id")
        try:
            success = start_assessment(str(alert_id), user_id)
        except Exception:
            logger.exception("Failed to start assessment for alert %s", alert_id)
            success = False

        if not success:
            return no_update, no_update, "Unable to start this assessment. It may already be in progress.", "analyst-validation-message error"

        updated_alert = get_assessment_alert(str(alert_id))
        if updated_alert is None:
            return no_update, no_update, "The assessment started, but the alert could not be reloaded.", "analyst-validation-message error"

        return (
            assessment_content(updated_alert),
            alert_context_card(updated_alert, "assessment"),
            "Assessment started successfully.",
            "analyst-validation-message success",
        )

    @app.callback(
        Output("assessment-content", "children", allow_duplicate=True),
        Output("assessment-context-bar", "children", allow_duplicate=True),
        Output("assessment-feedback", "children", allow_duplicate=True),
        Output("assessment-feedback", "className", allow_duplicate=True),
        Input("complete-review-btn", "n_clicks"),
        State("review-assessment", "value"),
        State("review-note", "value"),
        State("assessment-alert-id", "data"),
        prevent_initial_call=True,
    )
    def complete_review(n_clicks, assessment, note, alert_id):
        if not n_clicks:
            return no_update, no_update, no_update, no_update

        if not is_analyst():
            log_unauthorized("/alerts", "Tried to change an alert review.")
            return no_update, no_update, "Unauthorized access. Analyst privileges are required.", "analyst-validation-message error"

        if not alert_id or not validate_alert_id(str(alert_id)):
            return no_update, no_update, "The alert identifier is missing or invalid.", "analyst-validation-message error"

        if not assessment:
            return no_update, no_update, "Select an assessment.", "analyst-validation-message error"
        if not validate_choice(assessment, ALLOWED_ASSESSMENTS):
            return no_update, no_update, "Select a valid assessment.", "analyst-validation-message error"
        if not isinstance(note, str) or not note.strip():
            return no_update, no_update, "Add an analyst note.", "analyst-validation-message error"
        if not validate_analyst_note(note):
            return (
                no_update, no_update,
                "Invalid characters detected. Please use only allowed characters. "
                f"Maximum note length is {MAX_ANALYST_NOTE_LENGTH} characters.",
                "analyst-validation-message error",
            )

        user_id = session.get("user_id")
        try:
            success = complete_assessment(str(alert_id), user_id, assessment, note.strip())
        except Exception:
            logger.exception("Failed to complete assessment for alert %s", alert_id)
            success = False

        if not success:
            return no_update, no_update, "Unable to complete this assessment. Please try again.", "analyst-validation-message error"

        updated_alert = get_assessment_alert(str(alert_id))
        if updated_alert is None:
            return no_update, no_update, "The assessment was saved, but the alert could not be reloaded.", "analyst-validation-message error"

        return (
            assessment_content(updated_alert),
            alert_context_card(updated_alert, "assessment"),
            "Assessment completed successfully.",
            "analyst-validation-message success",
        )

    @app.callback(
        Output("analyst-note-counter", "children"),
        Input("review-note", "value"),
        prevent_initial_call=True,
    )
    def update_note_counter(value):
        return f"{len(value or '')} / {MAX_ANALYST_NOTE_LENGTH}"
