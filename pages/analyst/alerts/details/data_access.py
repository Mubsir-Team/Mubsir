"""Database access of the Alert Details view."""
from sqlalchemy import text

from database.data_access import engine
from database.field_encryption import decrypt_field


def load_alert(alert_id):
    """One alert with its prediction, employee and review outcome, or None."""
    query = text("""
        SELECT a.alert_ref AS alert_id, e.user_id, e.full_name, f.evaluation_date AS day, p.risk_score, p.model_version,
               p.shap_explanation_jsonb -> 'top_features' AS reasons, b.reference_start, b.reference_end,
               CASE a.alert_priority WHEN 'critical' THEN 'Critical' ELSE 'High' END AS priority,
               CASE a.alert_status WHEN 'open' THEN 'New' WHEN 'in_review' THEN 'Under Review' ELSE 'Reviewed' END AS status,
               r.assessment
        FROM mubsir_alerts a
        JOIN model_prediction_outputs p ON p.prediction_id = a.prediction_id
        JOIN behavior_features f ON f.feature_id = p.feature_id
        JOIN employee_profiles e ON e.employee_id = p.employee_id
        LEFT JOIN employee_behavior_baselines b ON b.baseline_id = f.baseline_id
        LEFT JOIN alert_reviews r ON r.alert_id = a.alert_ref
        WHERE a.alert_ref = :id""")
    with engine.connect() as conn:
        row = conn.execute(query, {"id": str(alert_id)}).mappings().one_or_none()
    # the name is stored encrypted; None (the user ID is shown) when it cannot be read
    if row is None:
        return None

    alert = dict(row)
    alert["full_name"] = decrypt_field(alert["full_name"])
    alert["assessment"] = decrypt_field(alert["assessment"])

    return alert
