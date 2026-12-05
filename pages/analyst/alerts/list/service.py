"""Prepares the Alerts list. No SQL and no components here."""
import math

import pandas as pd

from database.behaviour_data_access import recent_windows
from database.mubsir_evidence import main_channels, row_shares
from input_validation import validate_choice, validate_integer, validate_search
from pages.analyst.alerts.list import data_access as data
from pages.analyst.wording import short_reason

ALLOWED_ALERT_STATUSES = ("All", "New", "Under Review", "Reviewed")
ALLOWED_ALERT_PRIORITIES = ("All", "Critical", "High")
PAGE_SIZE = 10
ALERT_SEARCH_MAX_LENGTH = 10


def get_alert_filter_validation_message(status="All", search="", priority="All"):
    """Return a user-facing reason when an alert filter is invalid."""
    if not validate_choice(status, ALLOWED_ALERT_STATUSES):
        return "Select a valid alert status."

    if not validate_search(search, max_length=ALERT_SEARCH_MAX_LENGTH):
        return (
            "Search can contain English letters, numbers, spaces, "
            "and the following special characters only: _ . @ - "
            "Maximum length is 10 characters."
        )

    if not validate_choice(priority, ALLOWED_ALERT_PRIORITIES):
        return "Select a valid alert priority."

    return ""


def get_alerts(status="All", search="", priority="All", page=1):
    """{rows, total, page, pages} of the filters; only one page is read from the database.

    Load Alerts runs four queries: the role check (callback), the count, the
    page of alerts with their reasons, and the activity windows of that page.
    """
    if get_alert_filter_validation_message(status, search, priority):
        return {"rows": [], "total": 0, "page": 1, "pages": 1}
    search = (search or "").strip()
    total = data.count_alerts(status, priority, search)
    pages = max(1, math.ceil(total / PAGE_SIZE))
    page = min(int(page), pages) if validate_integer(page, minimum=1) else 1
    if total == 0:
        # A search for an employee who has no alert: say so, with the employee's highest score.
        employee = data.employee_highest(search) if search and status == "All" and priority == "All" else None
        return {"rows": [], "total": 0, "page": 1, "pages": 1, "no_alert": employee}
    df = data.load_alerts(status, priority, search, PAGE_SIZE, (page - 1) * PAGE_SIZE)
    if df.empty:
        return {"rows": [], "total": total, "page": page, "pages": pages}
    windows = recent_windows(list(zip(df["alert_id"], df["user_id"], df["day"])))
    rows = [{"alert_id": r.alert_id, "user": r.user_id, "day": pd.Timestamp(r.day), "score": float(r.risk_score),
             "priority": r.priority, "status": r.status, "reason": short_reason(r.reasons),
             "channels": main_channels(row_shares(windows[r.alert_id].iloc[-1]))}
            for r in df.itertuples()]
    return {"rows": rows, "total": total, "page": page, "pages": pages}


def get_alert_counts():
    return data.count_by_status()
