"""Database access of the Assessment view: one alert, and the two steps of its review."""

from sqlalchemy import text

from database.data_access import engine
from database.field_encryption import decrypt_field, encrypt_field


def load_alert(alert_id):
    """The alert with its review, or None."""
    query = text("""
        SELECT a.alert_ref AS alert_id, e.user_id, e.full_name, f.evaluation_date AS day, p.risk_score,
               CASE a.alert_priority WHEN 'critical' THEN 'Critical' ELSE 'High' END AS priority,
               CASE a.alert_status WHEN 'open' THEN 'New' WHEN 'in_review' THEN 'Under Review' ELSE 'Reviewed' END AS status,
               r.assessment, r.analyst_note, r.reviewed_by, r.started_at, r.reviewed_at
        FROM mubsir_alerts a
        JOIN model_prediction_outputs p ON p.prediction_id = a.prediction_id
        JOIN behavior_features f ON f.feature_id = p.feature_id
        JOIN employee_profiles e ON e.employee_id = p.employee_id
        LEFT JOIN alert_reviews r ON r.alert_id = a.alert_ref
        WHERE a.alert_ref = :alert_id
    """)

    with engine.connect() as conn:
        row = conn.execute(query, {"alert_id": str(alert_id)}).mappings().one_or_none()

    if row is None:
        return None

    alert = dict(row)
    alert["full_name"] = decrypt_field(alert["full_name"])
    alert["assessment"] = decrypt_field(alert["assessment"])
    alert["analyst_note"] = decrypt_field(alert["analyst_note"])

    return alert


def _alert_subject(conn, alert_id):
    """(employee User ID, activity day): written into the audit text, because alert numbers can be used again."""
    return tuple(conn.execute(
        text("""
            SELECT e.user_id, CAST(f.evaluation_date AS text)
            FROM mubsir_alerts a
            JOIN model_prediction_outputs p ON p.prediction_id = a.prediction_id
            JOIN behavior_features f ON f.feature_id = p.feature_id
            JOIN employee_profiles e ON e.employee_id = p.employee_id
            WHERE a.alert_ref = :alert_id
        """),
        {"alert_id": alert_id},
    ).one())


def start_alert_review(alert_id, user_id, audit):
    """audit(conn, employee, day) records it in the same transaction: both are saved, or neither."""
    with engine.begin() as conn:

        # MUBSIR creates alerts without a review row; the first review of an
        # open alert adds it here, in the same transaction as the status change.
        conn.execute(
            text("""
                INSERT INTO alert_reviews (alert_id, user_id)
                SELECT a.alert_ref, e.user_id
                FROM mubsir_alerts a
                JOIN model_prediction_outputs p
                    ON p.prediction_id = a.prediction_id
                JOIN employee_profiles e
                    ON e.employee_id = p.employee_id
                WHERE a.alert_ref = :alert_id
                  AND a.alert_status = 'open'
                ON CONFLICT (alert_id) DO NOTHING
            """),
            {"alert_id": alert_id},
        )

        review_result = conn.execute(
            text("""
                UPDATE alert_reviews
                SET
                    reviewed_by_user_id = :user_id,
                    reviewed_by = (
                        SELECT username
                        FROM "system users auth"
                        WHERE id = :user_id
                    ),
                    started_at = COALESCE(
                        started_at,
                        CURRENT_TIMESTAMP
                    )
                WHERE alert_id  = :alert_id
                  AND reviewed_at IS NULL
            """),
            {
                "user_id": user_id,
                "alert_id": alert_id,
            }
        )

        if review_result.rowcount != 1:
            return False

        alert_result = conn.execute(
            text("""
                UPDATE mubsir_alerts
                SET alert_status = 'in_review'
                WHERE alert_ref = :alert_id
                  AND alert_status = 'open'
            """),
            {"alert_id": alert_id}
        )

        if alert_result.rowcount != 1:
            raise ValueError("Alert status could not be updated.")

        audit(conn, *_alert_subject(conn, alert_id))

    return True


def complete_alert_review(
    alert_id,
    user_id,
    assessment,
    analyst_note,
    audit,
):
    """Save encrypted assessment and analyst note atomically."""
    encrypted_assessment = encrypt_field(assessment)
    encrypted_note = encrypt_field(analyst_note) if analyst_note else analyst_note

    with engine.begin() as conn:

        review_result = conn.execute(
            text("""
                UPDATE alert_reviews
                SET
                    reviewed_by_user_id = :user_id,
                    reviewed_by = (
                        SELECT username
                        FROM "system users auth"
                        WHERE id = :user_id
                    ),
                    assessment = :assessment,
                    analyst_note = :analyst_note,
                    reviewed_at = CURRENT_TIMESTAMP
                WHERE alert_id  = :alert_id
                  AND reviewed_at IS NULL
            """),
            {
                "user_id": user_id,
                "assessment": encrypted_assessment,
                "analyst_note": encrypted_note,
                "alert_id": alert_id,
            }
        )

        if review_result.rowcount != 1:
            return False

        alert_result = conn.execute(
            text("""
                UPDATE mubsir_alerts
                SET alert_status = 'closed'
                WHERE alert_ref = :alert_id
                  AND alert_status IN ('open', 'in_review')
            """),
            {"alert_id": alert_id}
        )

        if alert_result.rowcount != 1:
            raise ValueError("Alert status could not be updated.")

        audit(conn, *_alert_subject(conn, alert_id))

    return True
