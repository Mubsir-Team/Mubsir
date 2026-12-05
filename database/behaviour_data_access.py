"""Database access shared by the analyst pages: the scored workdays of an employee and the normal range."""
import pandas as pd
from sqlalchemy import text

from database.data_access import autocommit_engine
from database.result_cache import cached
from database.mubsir_evidence import CHANNELS, WINDOW, add_accumulation, channel_baseline

_COUNTS = """
               (u.daily_metrics_jsonb ->> 'external_email_count')::int AS email_n,
               (u.daily_metrics_jsonb ->> 'usb_copy_count')::int       AS usb_n,
               (u.daily_metrics_jsonb ->> 'www_upload_count')::int     AS web_n"""


def read(sql, **params):
    with autocommit_engine.connect() as conn:
        return pd.read_sql_query(text(sql), conn, params=params)


def employee_days(user_id):
    """(days, limits): every scored workday of one employee, oldest first, with the evidence columns, and
    {channel: (normal, normal limit)}; (None, {}) when the employee has no scored day."""
    days = read(f"""
        SELECT f.evaluation_date AS day, p.risk_score, p.risk_classification, p.prediction_id, {_COUNTS}
        FROM employee_profiles e
        JOIN model_prediction_outputs p ON p.employee_id = e.employee_id
        JOIN behavior_features f ON f.feature_id = p.feature_id
        JOIN user_day_aggregates u ON u.aggregate_id = f.aggregate_id
        WHERE e.user_id = :u ORDER BY f.evaluation_date""", u=str(user_id))
    if days.empty:
        return None, {}
    base = read("""SELECT b.baseline_metrics_jsonb AS m FROM employee_behavior_baselines b
                   JOIN employee_profiles e ON e.employee_id = b.employee_id WHERE e.user_id = :u""", u=str(user_id))
    baseline = base["m"].iloc[0] if not base.empty else {}
    days["day"] = pd.to_datetime(days["day"])
    return add_accumulation(days, baseline), {name: channel_baseline(baseline, prefix) for name, _, prefix, _ in CHANNELS}


def employee_window(user_id, end, n):
    """Cached _employee_window (see there): the rows change only when the model scores again."""
    key = (str(user_id), None if end is None else str(pd.Timestamp(end).date()), int(n))
    return cached("employee_window", key, lambda: _employee_window(user_id, end, n))


def _employee_window(user_id, end, n):
    """(days, limits): the last `n` working days of one employee up to `end`, oldest first.

    `end` defaults to the employee's latest scored day. The rows are the model's own rows (user_day_aggregates where
    is_workday), with the evidence columns added by add_accumulation and the day's latest risk score (NaN when the day
    was not scored). `limits` is {channel: (usual, limit)}. Returns (None, {}) when there is no row.
    """
    days = read(f"""
        SELECT u.activity_date AS day, b.baseline_metrics_jsonb AS baseline, s.risk_score, {_COUNTS}
        FROM employee_profiles e
        JOIN employee_behavior_baselines b ON b.employee_id = e.employee_id
        JOIN user_day_aggregates u ON u.employee_id = e.employee_id AND u.is_workday
        LEFT JOIN LATERAL (
            SELECT p.risk_score
            FROM behavior_features f
            JOIN model_prediction_outputs p ON p.feature_id = f.feature_id
            WHERE f.aggregate_id = u.aggregate_id
            ORDER BY p.prediction_id DESC
            LIMIT 1
        ) s ON TRUE
        WHERE e.user_id = :u
          AND u.activity_date <= COALESCE(CAST(:d AS date), (
              SELECT max(f.evaluation_date)
              FROM model_prediction_outputs p
              JOIN behavior_features f ON f.feature_id = p.feature_id
              WHERE p.employee_id = e.employee_id))
        ORDER BY u.activity_date DESC
        LIMIT :n""",
        u=str(user_id),
        d=None if end is None else pd.Timestamp(end).date(),
        n=int(n),
    )
    if days.empty:
        return None, {}

    baseline = days["baseline"].iloc[0] or {}
    days = days.drop(columns="baseline").iloc[::-1].reset_index(drop=True)     # oldest first
    days["day"] = pd.to_datetime(days["day"])
    limits = {name: channel_baseline(baseline, prefix) for name, _, prefix, _ in CHANNELS}
    return add_accumulation(days, baseline), limits


def recent_windows(items):
    """{key: the 10 scored workdays ending on that day, with the evidence columns} for items = [(key, user_id, day)].
    One query for all of them."""
    if not items:
        return {}
    df = read(f"""
        SELECT t.k, u.activity_date AS day, b.baseline_metrics_jsonb AS baseline, {_COUNTS}
        FROM unnest(CAST(:k AS text[]), CAST(:u AS text[]), CAST(:d AS date[])) AS t(k, usr, d)
        JOIN employee_profiles e ON e.user_id = t.usr
        JOIN employee_behavior_baselines b ON b.employee_id = e.employee_id
        CROSS JOIN LATERAL (SELECT x.activity_date, x.daily_metrics_jsonb FROM user_day_aggregates x
                            WHERE x.employee_id = e.employee_id AND x.is_workday AND x.activity_date <= t.d
                            ORDER BY x.activity_date DESC LIMIT :w) u
        ORDER BY t.k, u.activity_date""",
              k=[str(i[0]) for i in items], u=[str(i[1]) for i in items],
              d=[pd.Timestamp(i[2]).date() for i in items], w=WINDOW)
    return {k: add_accumulation(g, g["baseline"].iloc[0]) for k, g in df.groupby("k")}


def reasons_of(prediction_ids):
    """{prediction_id: the stored reasons, strongest first}."""
    if not prediction_ids:
        return {}
    df = read("""SELECT prediction_id, shap_explanation_jsonb -> 'top_features' AS top
                 FROM model_prediction_outputs WHERE prediction_id = ANY(:p)""", p=[int(x) for x in prediction_ids])
    return dict(zip(df["prediction_id"], df["top"]))


# The windows the model stores cumulative_deviation_<w>wd and nr_handoff_<w>wd for.
NORMAL_WINDOWS = (5, 10, 20)
_NORMAL_FEATURES = ("cumulative_deviation", "nr_handoff")


def _query_normal_ranges():
    """One query: the 95th percentile of each feature and window over all days the model scored Low."""
    keys = [(window, feature) for window in NORMAL_WINDOWS for feature in _NORMAL_FEATURES]
    percentiles = ", ".join(
        f"percentile_cont(0.95) WITHIN GROUP (ORDER BY (f.feature_values_jsonb ->> '{feature}_{window}wd')::float8)"
        f" AS {feature}_{window}"
        for window, feature in keys)
    row = read(f"""
        SELECT {percentiles}
        FROM model_prediction_outputs p
        JOIN behavior_features f ON f.feature_id = p.feature_id
        WHERE p.risk_classification = 'Low'""").iloc[0]

    ranges = {window: {} for window in NORMAL_WINDOWS}
    for window, feature in keys:
        value = row[f"{feature}_{window}"]
        ranges[window][feature] = float(value) if pd.notna(value) else None
    return ranges


def normal_ranges(ttl=None):
    """{window: {"cumulative_deviation": v, "nr_handoff": v}}: 95% of the days scored Low are at or below v.

    v is None when there is no such day. Kept until the model scores again (database.result_cache); `ttl` is no
    longer used and stays only so that older callers keep working.
    """
    return cached("normal_ranges", (), _query_normal_ranges)


def normal_buildup(ttl=None):
    """Upper end of the normal build-up over 10 working days (used by Alert Details)."""
    return normal_ranges()[10]["cumulative_deviation"]


# An employee needs this many days scored Low before their own usual build-up is used.
MIN_OWN_LOW_DAYS = 20


def employee_normal_buildup(user_id, window):
    """(v, n): 95% of this employee's own days scored Low have cumulative_deviation_<window>wd at or below v; n is the
    number of those days. v is None when n is 0."""
    def query():
        row = read(f"""
            SELECT count(*) AS n,
                   percentile_cont(0.95) WITHIN GROUP (
                       ORDER BY (f.feature_values_jsonb ->> 'cumulative_deviation_{int(window)}wd')::float8) AS v
            FROM employee_profiles e
            JOIN model_prediction_outputs p ON p.employee_id = e.employee_id
            JOIN behavior_features f ON f.feature_id = p.feature_id
            WHERE e.user_id = :u AND p.risk_classification = 'Low'""", u=str(user_id)).iloc[0]
        return (float(row["v"]) if pd.notna(row["v"]) else None), int(row["n"])
    return cached("employee_normal_buildup", (str(user_id), int(window)), query)


def scored_days():
    """One row per scored day, oldest first: day and the number of employees scored."""
    return cached("scored_days", (), lambda: read("""
        SELECT f.evaluation_date AS day, count(*) AS scored
        FROM behavior_features f JOIN model_prediction_outputs p ON p.feature_id = f.feature_id
        GROUP BY 1 ORDER BY 1"""))


def last_full_day(upto=None):
    """The latest scored day (on or before `upto`) on which at least half of the usual number of employees were
    scored. A holiday or the last day of the data, with only a few employees, is skipped. None when there is none."""
    days = scored_days()
    if days.empty:
        return None
    full = days[days["scored"] >= 0.5 * days["scored"].max()]
    if upto is not None:
        full = full[pd.to_datetime(full["day"]) <= pd.Timestamp(upto)]
    return None if full.empty else pd.Timestamp(full["day"].iloc[-1]).date()
