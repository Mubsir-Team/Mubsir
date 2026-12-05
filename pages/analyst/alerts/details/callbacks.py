"""Dash callbacks for the Alert Details view."""

import logging

from dash import Input, Output, State, no_update
from flask import session

from database.data_access import is_analyst
from input_validation import validate_alert_id
from pages.admin.audit_logs.audit_logs_service import log_unauthorized
from pages.analyst.alerts.assessment.service import start_assessment
from pages.analyst.alerts.details.page import action_bar
from pages.analyst.alerts.details.service import get_alert

logger = logging.getLogger(__name__)

_ERROR = "analyst-validation-message error"
_SUCCESS = "analyst-validation-message success"


def register_alert_details_callbacks(app):
    @app.callback(
        Output("alert-action-bar", "children"),
        Output("alert-action-message", "children"),
        Output("alert-action-message", "className"),
        Input("alert-start-btn", "n_clicks"),
        State("alert-detail-id", "data"),
        prevent_initial_call=True,
    )
    def start_review(n_clicks, alert_id):
        """One click: New -> Under Review (the same step as "Start assessment" on the assessment page)."""
        if not n_clicks:
            return no_update, no_update, no_update

        if not is_analyst():
            log_unauthorized("/alerts", "Tried to start an alert review.")
            return no_update, "Unauthorized access. Analyst privileges are required.", _ERROR

        if not alert_id or not validate_alert_id(str(alert_id)):
            return no_update, "The alert identifier is missing or invalid.", _ERROR

        alert_id, user_id = str(alert_id), session.get("user_id")
        try:
            success = start_assessment(alert_id, user_id)
        except Exception:
            logger.exception("Failed to start the review of alert %s", alert_id)
            success = False

        alert = get_alert(alert_id)          # show the status as it is stored now
        bar = action_bar(alert) if alert is not None else no_update
        if not success:
            return bar, "Unable to start this review. It may already be in progress.", _ERROR
        return bar, "Review started.", _SUCCESS
