"""Business logic of User Investigation.

Prepares one employee's last 5, 10 or 20 working days for the four cards of the page. The numbers follow the model's
own formulas (mubsir/features.py), so what the page shows is what the model saw:

* Cumulative deviation (RULE_CUMULATIVE): every day adds the activity above the employee's usual level; the page shows
  the running total as a percentage of the normal range.
* Channel switching (RULE_SWITCHING, nr_handoff): a "move" is a channel that becomes unusual on the day after another
  unusual day.

No SQL and no Dash components here: the database is read through database.behaviour_data_access, and the page module
turns the result into cards.
"""
import re

import numpy as np

from database.behaviour_data_access import (MIN_OWN_LOW_DAYS, employee_normal_buildup, employee_window, last_full_day,
                                            normal_ranges)
from database.mubsir_evidence import CHANNELS
from input_validation import validate_choice, validate_date, validate_integer, validate_user_id
from pages.analyst.investigation.investigation_data_access import load_alert_anchor, load_user_latest_risk_scores
from pages.analyst.investigation.risk_levels import classify_risk_level

# The analysis windows the model computes its switching and cumulative features for (in working days).
ALLOWED_WINDOWS = (5, 10, 20)

_ALERT_REF = re.compile(r"ALT-\d{4,}")


# --------------------------------------------------------------------------------------------------- input checks
def get_investigation_validation_message(user, window):
    """Return a user-facing message when the inputs are invalid, or an empty string when they are valid."""
    if not user:
        return "Please select an employee to investigate."
    if not isinstance(user, str) or not validate_user_id(user):
        return "The selected user identifier is invalid."
    if not validate_integer(window, minimum=1, maximum=20) or int(window) not in ALLOWED_WINDOWS:
        return "Select an analysis window of 5, 10 or 20 working days."
    return ""


def get_investigation_users():
    """User IDs that can be investigated (employees with at least one model result)."""
    return get_investigation_employees()[0]


def get_alert_anchor(alert_id):
    """The alert the page was opened from (see load_alert_anchor), or None when the reference is missing or malformed."""
    if not alert_id or not _ALERT_REF.fullmatch(str(alert_id)):
        return None
    return load_alert_anchor(alert_id)


def clean_anchor(anchor):
    """The alert anchor sent back by the browser (dcc.Store), or None when any part of it is not valid.

    The store is filled by the server at page load, but the browser can change it, so every field is checked again
    before it reaches a query (the day) or the page (alert, employee, status, priority, score).
    """
    if not isinstance(anchor, dict):
        return None
    alert, user, day = anchor.get("alert"), anchor.get("user"), anchor.get("day")
    score = anchor.get("risk_score")
    if not (
        isinstance(alert, str) and _ALERT_REF.fullmatch(alert)
        and isinstance(user, str) and validate_user_id(user)
        and validate_date(day)
        and isinstance(score, (int, float)) and not isinstance(score, bool) and 0 <= score <= 100
        and validate_choice(anchor.get("status"), ("New", "Under Review", "Reviewed"))
        and validate_choice(anchor.get("priority"), ("Critical", "High"))
        and (anchor.get("full_name") is None or isinstance(anchor.get("full_name"), str))
    ):
        return None
    return anchor


def anchor_day(anchor, user):
    """The alert day when the page shows the alert's own employee, otherwise None (meaning: the latest scored day)."""
    if anchor and anchor.get("user") == user and anchor.get("day"):
        return anchor["day"]
    return None


# --------------------------------------------------------------------------------------------------- calculations
def _unusual_channels(rows, limits):
    """Boolean matrix [day, channel]: the channel is above the employee's usual level (P50) that day.

    A channel the employee never used before has no usual level and is never counted as unusual.
    """
    columns = []
    for name, count_column, *_ in CHANNELS:
        usual, limit = limits[name]
        if limit is None:
            columns.append(np.zeros(len(rows), dtype=bool))
        else:
            columns.append(rows[count_column].fillna(0).to_numpy() > usual)
    return np.column_stack(columns)


def _channel_moves(unusual):
    """Boolean matrix [day, channel]: the channel became unusual on the day after another unusual day (a "move")."""
    previous_day = np.vstack([np.zeros((1, unusual.shape[1]), dtype=bool), unusual[:-1]])
    previous_day_had_any = previous_day.any(axis=1)[:, None]
    return unusual & ~previous_day & previous_day_had_any


def _first_crossing(percent):
    """Index of the first day the running total passed 100% of the normal range, or None."""
    if percent is None or not (percent > 100).any():
        return None
    return int(np.argmax(percent > 100))


def get_investigation_data(user, window, end=None):
    """Everything the four cards show for `user` over the last `window` working days up to `end`.

    `end` defaults to the employee's latest scored day. Returns None when the inputs are invalid or there is no data.

    Keys of the result:
        days         one row per working day (oldest first): day, risk_score, channel counts and ex_<channel> amounts
        w            the window, as an int
        limits       {channel: (usual, limit)}: the employee's P50 and P95 per channel
        unusual      [day, channel] channel above its usual level
        moved        [day, channel] channel became unusual after another unusual day
        moves        number of moves in the window
        usual_moves  the normal number of moves for this window (P95 over days scored Low)
        added        per day: activity above the usual level, summed over the channels
        pct          per day: running total of `added` as a % of the usual build-up (None when it is unknown)
        cross        index of the day the running total passed 100%, or None
        reference    "own": the usual build-up is this employee's (P95 over their days scored Low);
                     "all": it is all employees' (the employee has fewer than MIN_OWN_LOW_DAYS such days)
        low_days     this employee's days scored Low
        note         a sentence when the employee's data ends before the system's last full day, else None
    """
    if get_investigation_validation_message(user, window):
        return None
    window = int(window)

    # One extra day before the window: a move on the first day depends on the day before it.
    rows, limits = employee_window(user, end, window + 1)
    if rows is None:
        return None

    unusual = _unusual_channels(rows, limits)
    moved = _channel_moves(unusual)
    days = rows.tail(window).reset_index(drop=True)

    added = days[[f"ex_{name}" for name, *_ in CHANNELS]].sum(axis=1).to_numpy()
    normal = normal_ranges()[window]
    # The line of the Cumulative card: this employee's own usual build-up, or all employees' when the employee has
    # too few days scored Low (or never built up on them).
    own, low_days = employee_normal_buildup(user, window)
    if own and low_days >= MIN_OWN_LOW_DAYS:
        normal_total, reference = own, "own"
    else:
        normal_total, reference = normal["cumulative_deviation"], "all"
    percent = 100 * np.cumsum(added) / normal_total if normal_total else None

    # Opened without an alert: say so when this employee's data ends before the system's last full day.
    note = None
    if end is None:
        system_day, employee_day = last_full_day(), days["day"].iloc[-1].date()
        if system_day is not None and employee_day < system_day:
            note = f"No activity analysed for this employee after {employee_day:%d %b %Y}."

    in_window = slice(-window, None)
    return {
        "days": days,
        "w": window,
        "limits": limits,
        "unusual": unusual[in_window],
        "moved": moved[in_window],
        "moves": int(moved[in_window].sum()),
        "usual_moves": normal["nr_handoff"],
        "added": added,
        "pct": percent,
        "cross": _first_crossing(percent),
        "reference": reference,
        "low_days": low_days,
        "note": note,
    }


def get_investigation_employees():
    """(employee User IDs, {User ID: risk level}) for the page, from ONE database read.

    The Employee list and the Risk Level filter used to be two queries that both
    read the employee list; the latest-score query already returns every
    employee with a result.
    """
    scores = load_user_latest_risk_scores()
    users = sorted(scores)
    risk_levels = {
        user_id: level
        for user_id, score in scores.items()
        if score is not None and (level := classify_risk_level(score)) is not None
    }
    return users, risk_levels


def get_investigation_user_risk_levels():
    """Mapping of employee User ID to its latest real model risk classification."""
    return get_investigation_employees()[1]
