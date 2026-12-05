"""Business/data services for Analyst Assessment Notes."""

from pages.admin.audit_logs.audit_logs_service import log_action
from pages.analyst.alerts.assessment.data_access import complete_alert_review, load_alert, start_alert_review


ALLOWED_ASSESSMENTS = (
    "Confirmed Exfiltration",
    "Benign Activity",
    "False Positive",
)


def get_assessment_alert(alert_id):
    return load_alert(str(alert_id))


def _audit(action, alert_id, analyst_user_id, what):
    def record(conn, employee, day):
        log_action(
            user_id=analyst_user_id,
            action=action,
            entity_id=alert_id,
            description=f"{what} Employee {employee}, activity of {day}.",
            conn=conn,
        )

    return record


def start_assessment(alert_id, analyst_user_id):
    return start_alert_review(
        alert_id, analyst_user_id,
        _audit("ALERT_REVIEW_STARTED", alert_id, analyst_user_id, "Review started."),
    )


def complete_assessment(alert_id, analyst_user_id, assessment, note):
    return complete_alert_review(
        alert_id, analyst_user_id, assessment, note,
        _audit("ALERT_REVIEW_COMPLETED", alert_id, analyst_user_id, f"Review completed: {assessment}."),
    )
