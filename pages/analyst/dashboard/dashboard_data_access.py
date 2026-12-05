"""Database access of the Dashboard. Every query returns a summary or only the rows the page shows."""
from sqlalchemy import text

from database.behaviour_data_access import read
from database.data_access import autocommit_engine

_ALERT = """FROM mubsir_alerts a
        JOIN model_prediction_outputs p ON p.prediction_id = a.prediction_id
        JOIN behavior_features f ON f.feature_id = p.feature_id"""


def latest_day():
    with autocommit_engine.connect() as conn:
        return conn.execute(text("SELECT max(evaluation_date) FROM behavior_features")).scalar_one()


def last_run():
    with autocommit_engine.connect() as conn:
        return conn.execute(text("SELECT max(scored_at) FROM model_prediction_outputs")).scalar_one()


def daily_levels(start, end):
    """Per scored day: employees scored, at high risk and suspicious, the highest and average risk score, and the highest
    score of each level (high_top, suspicious_top, normal_top)."""
    return read("""
        SELECT f.evaluation_date AS day, count(*) AS scored, max(p.risk_score) AS highest, avg(p.risk_score) AS average,
               max(p.risk_score) FILTER (WHERE p.risk_classification = 'High')   AS high_top,
               max(p.risk_score) FILTER (WHERE p.risk_classification = 'Medium') AS suspicious_top,
               max(p.risk_score) FILTER (WHERE p.risk_classification NOT IN ('High', 'Medium')) AS normal_top,
               count(*) FILTER (WHERE p.risk_classification = 'High')   AS high,
               count(*) FILTER (WHERE p.risk_classification = 'Medium') AS suspicious
        FROM behavior_features f JOIN model_prediction_outputs p ON p.feature_id = f.feature_id
        WHERE f.evaluation_date BETWEEN :s AND :e GROUP BY 1 ORDER BY 1""", s=start, e=end)


def daily_alerts(start, end):
    """Alerts per activity day, by what has been done with them."""
    return read(f"""
        SELECT f.evaluation_date AS day,
               count(*) FILTER (WHERE a.alert_status = 'open')      AS not_reviewed,
               count(*) FILTER (WHERE a.alert_status = 'in_review') AS in_review,
               count(*) FILTER (WHERE a.alert_status = 'closed')    AS reviewed
        {_ALERT} WHERE f.evaluation_date BETWEEN :s AND :e GROUP BY 1 ORDER BY 1""", s=start, e=end)


def employee_levels(start, end, history_from):
    """One row per employee scored in [start, end]: the latest score, the score 5 scored days before, and the peak of
    the last 30 scored days."""
    return read("""
        WITH r AS (
            SELECT p.employee_id, p.prediction_id, p.risk_score, p.risk_classification, f.evaluation_date AS day,
                   row_number() OVER (PARTITION BY p.employee_id ORDER BY f.evaluation_date DESC) AS rn
            FROM behavior_features f JOIN model_prediction_outputs p ON p.feature_id = f.feature_id
            WHERE f.evaluation_date BETWEEN :h AND :e)
        SELECT e.user_id, l.prediction_id, l.risk_score, l.risk_classification, l.day, o.risk_score AS before, k.peak
        FROM r l
        JOIN employee_profiles e ON e.employee_id = l.employee_id
        LEFT JOIN r o ON o.employee_id = l.employee_id AND o.rn = 6
        JOIN (SELECT employee_id, max(risk_score) AS peak FROM r WHERE rn <= 30 GROUP BY 1) k ON k.employee_id = l.employee_id
        WHERE l.rn = 1 AND l.day >= :s
        ORDER BY l.risk_score DESC""", s=start, e=end, h=history_from)


def latest_levels(start, end):
    """Employees by the class of their latest scored day in [start, end]: {'High': n, 'Medium': n, 'Low': n}."""
    df = read("""
        SELECT c, count(*) AS n FROM (
            SELECT DISTINCT ON (p.employee_id) p.risk_classification AS c
            FROM behavior_features f JOIN model_prediction_outputs p ON p.feature_id = f.feature_id
            WHERE f.evaluation_date BETWEEN :s AND :e
            ORDER BY p.employee_id, f.evaluation_date DESC) x GROUP BY 1""", s=start, e=end)
    return dict(zip(df["c"], df["n"]))


def channel_activity(start, end, min_days):
    """Per channel: employees above their own normal limit on more than `min_days` working days of [start, end], and
    every employee with activity in [start, end] (the same total for each channel)."""
    return read("""
        WITH d AS (
            SELECT u.employee_id,
                   (u.daily_metrics_jsonb ->> 'external_email_count')::float8 > (b.baseline_metrics_jsonb ->> 'email_count_p95')::float8 AS em,
                   (u.daily_metrics_jsonb ->> 'usb_copy_count')::float8 > (b.baseline_metrics_jsonb ->> 'usb_copy_p95')::float8 AS us,
                   (u.daily_metrics_jsonb ->> 'www_upload_count')::float8 > (b.baseline_metrics_jsonb ->> 'http_upload_p95')::float8 AS we
            FROM user_day_aggregates u JOIN employee_behavior_baselines b ON b.employee_id = u.employee_id
            WHERE u.is_workday AND u.activity_date BETWEEN :s AND :e),
        e AS (
            SELECT employee_id, count(*) FILTER (WHERE em) AS em, count(*) FILTER (WHERE us) AS us, count(*) FILTER (WHERE we) AS we
            FROM d GROUP BY 1)
        SELECT 'Email' AS channel, count(*) FILTER (WHERE em > :k) AS employees, count(*) AS total FROM e
        UNION ALL SELECT 'USB', count(*) FILTER (WHERE us > :k), count(*) FROM e
        UNION ALL SELECT 'Web', count(*) FILTER (WHERE we > :k), count(*) FROM e""", s=start, e=end, k=min_days)


def highest_in_period(start, end):
    """The highest risk score of [start, end]: (user_id, encrypted full name, day, risk_score), or None."""
    df = read("""
        SELECT e.user_id, e.full_name, f.evaluation_date AS day, p.risk_score
        FROM behavior_features f JOIN model_prediction_outputs p ON p.feature_id = f.feature_id
        JOIN employee_profiles e ON e.employee_id = p.employee_id
        WHERE f.evaluation_date BETWEEN :s AND :e
        ORDER BY p.risk_score DESC, f.evaluation_date DESC, e.user_id LIMIT 1""", s=start, e=end)
    return None if df.empty else df.iloc[0]


def high_days_per_employee():
    """Every employee with a result: the number of days scored High over all the results."""
    return read("""
        SELECT e.user_id, count(*) FILTER (WHERE p.risk_classification = 'High') AS high_days, count(*) AS days,
               min(f.evaluation_date) AS first_day, max(f.evaluation_date) AS last_day
        FROM behavior_features f JOIN model_prediction_outputs p ON p.feature_id = f.feature_id
        JOIN employee_profiles e ON e.employee_id = p.employee_id
        GROUP BY e.user_id""")


def alert_counts():
    """Alerts by status and priority, all dates."""
    with autocommit_engine.connect() as conn:
        rows = conn.execute(text("SELECT alert_status, alert_priority, count(*) FROM mubsir_alerts GROUP BY 1, 2")).all()
    return {(s, p): int(n) for s, p, n in rows}


def early_warning(start, end, low, high, limit):
    """Employees whose highest score in [start, end] is above `low` and at most `high` (they came close to an alert
    but never reached it in the period) and who have no alert that is New or Under Review: the highest first, with
    the day of that score. Alert statuses change without scoring, so this is never cached."""
    return read("""
        SELECT e.user_id, max(p.risk_score) AS peak,
               (array_agg(f.evaluation_date ORDER BY p.risk_score DESC, f.evaluation_date DESC))[1] AS peak_day
        FROM behavior_features f JOIN model_prediction_outputs p ON p.feature_id = f.feature_id
        JOIN employee_profiles e ON e.employee_id = p.employee_id
        WHERE f.evaluation_date BETWEEN :s AND :e
          AND NOT EXISTS (SELECT 1 FROM mubsir_alerts a JOIN model_prediction_outputs q ON q.prediction_id = a.prediction_id
                          WHERE q.employee_id = p.employee_id AND a.alert_status IN ('open', 'in_review'))
        GROUP BY e.user_id
        HAVING max(p.risk_score) > :low AND max(p.risk_score) <= :high
        ORDER BY peak DESC, e.user_id
        LIMIT :n""", s=start, e=end, low=low, high=high, n=limit)
