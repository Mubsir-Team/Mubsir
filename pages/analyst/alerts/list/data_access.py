"""Database access of the Alerts list: only the rows of the page that is shown."""
from sqlalchemy import text

from database.behaviour_data_access import read
from database.data_access import engine

_STATUS = {"New": "open", "Under Review": "in_review", "Reviewed": "closed"}
_FROM = """FROM mubsir_alerts a
        JOIN model_prediction_outputs p ON p.prediction_id = a.prediction_id
        JOIN behavior_features f ON f.feature_id = p.feature_id
        JOIN employee_profiles e ON e.employee_id = p.employee_id"""


def _where(status, priority, search):
    """Fixed SQL fragments and the parameters they use."""
    conditions, params = ["TRUE"], {}
    if status in _STATUS:
        conditions.append("a.alert_status = :status")
        params["status"] = _STATUS[status]
    if priority in ("Critical", "High"):
        conditions.append("a.alert_priority = :priority")
        params["priority"] = priority.lower()
    if search:
        # '!' is the LIKE escape character, so '_' in an ID is treated literally
        escaped = search.replace("!", "!!").replace("%", "!%").replace("_", "!_")
        conditions.append("(a.alert_ref ILIKE :search ESCAPE '!' OR e.user_id ILIKE :search ESCAPE '!')")
        params["search"] = f"%{escaped}%"
    return " AND ".join(conditions), params


def count_alerts(status, priority, search):
    where, params = _where(status, priority, search)
    with engine.connect() as conn:
        return int(conn.execute(text(f"SELECT count(*) {_FROM} WHERE {where}"), params).scalar_one())


def load_alerts(status, priority, search, limit, offset):
    """One page of alerts: the latest activity day first, then Critical before High, then New, Under Review, Reviewed.

    The stored reasons (top SHAP factors) come with the rows, from the
    prediction already joined here: no separate reasons query is needed.
    """
    where, params = _where(status, priority, search)
    return read(f"""
        SELECT a.alert_ref AS alert_id, e.user_id, f.evaluation_date AS day, p.risk_score, p.prediction_id,
               p.shap_explanation_jsonb -> 'top_features' AS reasons,
               CASE a.alert_priority WHEN 'critical' THEN 'Critical' ELSE 'High' END AS priority,
               CASE a.alert_status WHEN 'open' THEN 'New' WHEN 'in_review' THEN 'Under Review' ELSE 'Reviewed' END AS status
        {_FROM} WHERE {where}
        ORDER BY f.evaluation_date DESC, (a.alert_priority = 'critical') DESC,
                 CASE a.alert_status WHEN 'open' THEN 0 WHEN 'in_review' THEN 1 ELSE 2 END, p.risk_score DESC, a.alert_id DESC
        LIMIT :limit OFFSET :offset""", **params, limit=limit, offset=offset)


def employee_highest(user_id):
    """(User ID, highest risk score) of the employee with exactly this User ID, or None when there is no such employee
    with a result."""
    with engine.connect() as conn:
        row = conn.execute(text("""
            SELECT e.user_id, max(p.risk_score) FROM employee_profiles e
            JOIN model_prediction_outputs p ON p.employee_id = e.employee_id
            WHERE upper(e.user_id) = upper(:u) GROUP BY e.user_id"""), {"u": user_id}).one_or_none()
    return None if row is None or row[1] is None else (row[0], float(row[1]))


def count_by_status():
    with engine.connect() as conn:
        rows = conn.execute(text("SELECT alert_status, alert_priority, count(*) FROM mubsir_alerts GROUP BY 1, 2")).all()
    names = {v: k for k, v in _STATUS.items()}
    return {(names[s], p.capitalize()): int(n) for s, p, n in rows}
