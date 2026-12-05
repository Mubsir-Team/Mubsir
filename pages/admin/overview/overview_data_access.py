"""Database access of the System Overview."""

from sqlalchemy import text

from database.behaviour_data_access import read
from database.data_access import autocommit_engine


_ALERT = """FROM mubsir_alerts a JOIN model_prediction_outputs p ON p.prediction_id = a.prediction_id
        JOIN behavior_features f ON f.feature_id = p.feature_id"""


def _one(sql):
    with autocommit_engine.connect() as conn:
        return dict(conn.execute(text(sql)).mappings().one())


def load_counts():
    """Every count of the page, in one round trip.

    total_employees: every employee in the directory; model_employees: those the model scores (they have a baseline).
    critical_alerts: alerts of priority Critical, as on the Alerts page.
    """
    return _one("""
        SELECT * FROM
          (SELECT count(*) AS total_users, count(*) FILTER (WHERE is_active = 1) AS active_users,
                  count(*) FILTER (WHERE is_active = 0) AS inactive_users FROM "system users auth") u,
          (SELECT count(*) AS total_employees, count(*) FILTER (WHERE account_status = 'Active') AS active_employees,
                  count(*) FILTER (WHERE account_status = 'Inactive') AS inactive_employees FROM employee_profiles) e,
          (SELECT count(*) AS model_employees FROM employee_behavior_baselines) m,
          (SELECT count(*) AS total_alerts, count(*) FILTER (WHERE a.alert_priority = 'critical') AS critical_alerts,
                  count(*) FILTER (WHERE a.alert_status = 'open') AS new_alerts,
                  count(*) FILTER (WHERE a.alert_status = 'in_review') AS under_review,
                  count(*) FILTER (WHERE a.alert_status = 'closed') AS reviewed
           FROM mubsir_alerts a JOIN model_prediction_outputs p ON p.prediction_id = a.prediction_id) a""")


def load_recent_alerts(limit=10):
    return read(f"""
        SELECT a.alert_ref AS alert_id, e.user_id, f.evaluation_date AS timestamp, p.risk_score,
               CASE p.risk_classification WHEN 'High' THEN 'High risk' WHEN 'Medium' THEN 'Suspicious' ELSE 'Normal' END AS classification,
               CASE a.alert_status WHEN 'open' THEN 'New' WHEN 'in_review' THEN 'Under Review' ELSE 'Reviewed' END AS alert_status,
               r.reviewed_by
        {_ALERT} JOIN employee_profiles e ON e.employee_id = p.employee_id
        LEFT JOIN alert_reviews r ON r.alert_id = a.alert_ref
        ORDER BY p.risk_score DESC LIMIT :n""", n=limit)


def load_alerts_per_week():
    return read(f"""SELECT date_trunc('week', f.evaluation_date)::date AS week, count(*) AS alerts {_ALERT} GROUP BY 1 ORDER BY 1""")
