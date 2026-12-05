"""Database access of User Investigation."""
from sqlalchemy import text

from database.data_access import engine
from database.field_encryption import decrypt_field
from database.result_cache import cached


def load_users():
    """Employees that have at least one result (an index look-up per employee; no result rows are read)."""
    with engine.connect() as conn:
        return list(conn.execute(text("""
            SELECT e.user_id FROM employee_behavior_baselines b JOIN employee_profiles e ON e.employee_id = b.employee_id
            WHERE EXISTS (SELECT 1 FROM model_prediction_outputs p WHERE p.employee_id = e.employee_id)
            ORDER BY e.user_id""")).scalars())


def load_alert_anchor(alert_ref):
    """(user, day, alert, status, priority) of one alert, for opening the investigation on that day; None when unknown."""
    with engine.connect() as conn:
        row = conn.execute(text("""
            SELECT e.user_id, e.full_name, f.evaluation_date::text AS day, a.alert_ref, p.risk_score,
                   CASE a.alert_status WHEN 'open' THEN 'New' WHEN 'in_review' THEN 'Under Review' ELSE 'Reviewed' END AS status,
                   CASE a.alert_priority WHEN 'critical' THEN 'Critical' ELSE 'High' END AS priority
            FROM mubsir_alerts a JOIN model_prediction_outputs p ON p.prediction_id = a.prediction_id
            JOIN behavior_features f ON f.feature_id = p.feature_id JOIN employee_profiles e ON e.employee_id = p.employee_id
            WHERE a.alert_ref = :a"""), {"a": str(alert_ref)}).one_or_none()
    if row is None:
        return None
    return {
        "user": row[0], "full_name": decrypt_field(row[1]), "day": row[2],
        "alert": row[3], "risk_score": float(row[4]), "status": row[5], "priority": row[6],
    }


def load_user_latest_risk_scores():
    """{user_id: latest model risk score or None} of every employee with a result; kept until the model scores again."""
    return cached("user_latest_risk_scores", (), _query_user_latest_risk_scores)


def _query_user_latest_risk_scores():
    with engine.connect() as conn:
        rows = conn.execute(text("""
            SELECT e.user_id, latest.risk_score
            FROM employee_behavior_baselines b
            JOIN employee_profiles e ON e.employee_id = b.employee_id
            JOIN LATERAL (
                SELECT p.risk_score
                FROM model_prediction_outputs p
                JOIN behavior_features f ON f.feature_id = p.feature_id
                WHERE p.employee_id = e.employee_id
                ORDER BY f.evaluation_date DESC, p.prediction_id DESC
                LIMIT 1
            ) latest ON TRUE
            ORDER BY e.user_id
        """)).all()

    # Every employee with a result is listed, also one whose latest score is
    # missing (None), so this one read also gives the Employee list.
    return {
        str(user_id): (None if score is None else float(score))
        for user_id, score in rows
    }
