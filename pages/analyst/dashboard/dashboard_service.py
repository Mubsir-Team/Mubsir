"""Prepares the Dashboard. No SQL and no components here."""
import pandas as pd

from database.behaviour_data_access import last_full_day, scored_days
from database.field_encryption import decrypt_field
from database.mubsir_evidence import HIGH, SUSPICIOUS
from database.result_cache import cached
from input_validation import validate_date_range
from pages.analyst.dashboard import dashboard_data_access as data

WARNING_ROWS, DEFAULT_WORKDAYS = 5, 10
# The default period ends on this day (a Sunday, so its last working day is Friday 27 May), and the days after it are
# left for the demo. Used only when the data reaches it; otherwise the period ends on the last full day.
DEFAULT_END = pd.Timestamp("2011-05-29").date()
# Where unusual activity goes: an employee counts for a channel when above the own normal limit on more than this many
# working days of the period (0: at least one day). The bar is the share of every employee with activity in the period.
CHANNEL_MIN_DAYS = 0
# Employee Risk Exposure: days scored High over all the results. 0 = Never, 1 to OCCASIONAL_MAX_DAYS = Sometimes,
# more = Frequently (five days: a working week).
OCCASIONAL_MAX_DAYS = 4
EXPOSURE_LEVELS = ("Never High", "Sometimes High", "Frequently High")


def get_dashboard_validation_message(start_date=None, end_date=None):
    """Return a readable message for an invalid dashboard date range."""
    if not validate_date_range(start_date, end_date):
        return "Enter valid dates and make sure the start date is not after the end date."
    return ""


def get_dashboard_date_range():
    """(start, end, latest): the default period ends on DEFAULT_END (or on the last full day when the data ends
    before it) and starts DEFAULT_WORKDAYS scored days back, counting the last working day up to the end; latest is
    the latest scored day, the last day that can be picked."""
    latest = data.latest_day() or pd.Timestamp.today().date()
    end = last_full_day() or latest
    end = min(end, DEFAULT_END)
    days = pd.to_datetime(scored_days()["day"])
    days = days[days <= pd.Timestamp(end)]
    start = days.iloc[-DEFAULT_WORKDAYS] if len(days) >= DEFAULT_WORKDAYS else (days.iloc[0] if len(days) else pd.Timestamp(end))
    return start.date().isoformat(), end.isoformat(), latest.isoformat()


def _highest(start, end):
    """The highest risk score of the period, with the employee and the day; None when nobody was scored in it."""
    row = cached("highest_in_period", (start, end), lambda: data.highest_in_period(start, end))
    if row is None:
        return None
    name = decrypt_field(row["full_name"]) if row["full_name"] else None
    return {"score": float(row["risk_score"]), "user": row["user_id"], "name": name, "day": pd.Timestamp(row["day"])}


def exposure_levels(high_days):
    """Employee Risk Exposure of one employee from the number of days scored High over all the results."""
    if high_days == 0:
        return "Never High"
    return "Sometimes High" if high_days <= OCCASIONAL_MAX_DAYS else "Frequently High"


def _exposure():
    """{level: employees}, and the first and last day of all the results; each employee counted once."""
    df = cached("high_days_per_employee", (), data.high_days_per_employee)
    levels = df["high_days"].astype(int).map(exposure_levels).value_counts() if len(df) else pd.Series(dtype=int)
    counts = {name: int(levels.get(name, 0)) for name in EXPOSURE_LEVELS}
    span = (pd.Timestamp(df["first_day"].min()), pd.Timestamp(df["last_day"].max())) if len(df) else (None, None)
    return counts, span


def get_dashboard_data(start_date, end_date):
    start, end = pd.Timestamp(start_date).date(), pd.Timestamp(end_date).date()
    people = cached("employee_levels", (start, end), lambda: data.employee_levels(start, end, start - pd.Timedelta(days=60)))
    daily = cached("daily_levels", (start, end), lambda: data.daily_levels(start, end))
    raised = data.daily_alerts(start, end)        # alert statuses change without scoring: never cached
    for d in (daily, raised):
        d["day"] = pd.to_datetime(d["day"])
    daily = daily.merge(raised, on="day", how="left").fillna({"not_reviewed": 0, "in_review": 0, "reviewed": 0})
    daily["raised"] = daily["not_reviewed"] + daily["in_review"] + daily["reviewed"]
    # a day on which few employees worked (a holiday) says nothing about the risk
    daily["partial"] = daily["scored"] < 0.5 * daily["scored"].max() if len(daily) else False

    # Early warning: employees who reached the Suspicious band (above 60, up to 85) in the period, never reached High
    # in it, and have no open alert: close to an alert, not there yet.
    rising = data.early_warning(start, end, SUSPICIOUS, HIGH, WARNING_ROWS)

    highest = _highest(start, end)
    exposure, span = _exposure()
    n = data.alert_counts()
    total = lambda s: sum(v for (status, _), v in n.items() if status == s)
    run = data.last_run()
    return {
        "start": pd.Timestamp(start), "end": pd.Timestamp(end), "daily": daily,
        "waiting": total("open"),
        "people": len(people), "high": int((people["risk_score"] > HIGH).sum()),
        "suspicious": int(((people["risk_score"] > SUSPICIOUS) & (people["risk_score"] <= HIGH)).sum()),
        "raised": {k: int(daily[k].sum()) if len(daily) else 0 for k in ("not_reviewed", "in_review", "reviewed")},
        "rising": [{"user": r.user_id, "score": float(r.peak), "day": pd.Timestamp(r.peak_day)} for r in rising.itertuples()],
        "channels": cached("channel_activity", (start, end),
                           lambda: data.channel_activity(start, end, CHANNEL_MIN_DAYS)).to_dict("records"),
        "highest": highest,
        "exposure": exposure, "exposure_span": span,
        "last_day": daily["day"].max() if len(daily) else None,
        "last_run": pd.Timestamp(run).tz_convert("UTC") if run is not None else None,
    }
