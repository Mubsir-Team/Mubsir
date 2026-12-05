"""
Audit Logs service layer.

This module contains application-level validation, formatting and orchestration
only. SQL statements and database connections belong in
database.audit_logs_data_access. Event types and categories are defined in
pages.admin.audit_logs.audit_events.
"""

import ipaddress
import logging
import re
import threading
import time
from datetime import date, datetime

from database import audit_logs_data_access as audit_logs_db
from input_validation import validate_search
from pages.admin.audit_logs.audit_events import (
    AUDIT_EVENTS,
    NO_ACTOR_EVENTS,
    OUTCOME_LABELS,
    RETIRED_EVENTS,
    AuditCategory,
    AuditOutcome,
    actions_labelled,
    category_label,
    category_options,
    event_category,
    event_outcome,
    events_in,
    humanize,
    outcome_options,
    resolve_event,
    stored_categories,
)


logger = logging.getLogger(__name__)

PAGE_SIZE = 25
MAX_BIGINT = 9_223_372_036_854_775_807
MAX_SEARCH_LENGTH = 100
SEARCH_VALIDATION_MESSAGE = (
    "Some of these characters cannot be used in a search. "
    "Please try letters and numbers."
)
MAX_FILTER_VALUE_LENGTH = 255
MAX_MULTI_VALUES = 200
MAX_ACTION_LENGTH = 100
MAX_USER_AGENT_LENGTH = 512

# Dropdown options are read from the database at most once per TTL window,
# shared by all users of this worker process.
FILTER_OPTIONS_TTL_SECONDS = 60

_VALID_CATEGORIES = {category.value for category in AuditCategory}
_VALID_OUTCOMES = {outcome.value for outcome in AuditOutcome}

_options_cache = {"value": None, "expires_at": 0.0}
_options_lock = threading.Lock()


# --------------------------------------------------------------------------
# VALIDATION HELPERS
# --------------------------------------------------------------------------

def _normalise_multi(value, field_name):
    if value in (None, ""):
        return []

    if not isinstance(value, (list, tuple)):
        raise ValueError(f"{field_name} filter must be a list.")

    if len(value) > MAX_MULTI_VALUES:
        raise ValueError(f"Too many values selected for {field_name}.")

    return list(dict.fromkeys(value))


def _validate_text_values(values, field_name):
    for item in values:
        if (
            not isinstance(item, str)
            or not item
            or len(item) > MAX_FILTER_VALUE_LENGTH
            or "\x00" in item
        ):
            raise ValueError(f"One or more selected {field_name} values are invalid.")


def _parse_date(value, field_name):
    if value in (None, ""):
        return None

    if isinstance(value, datetime):
        return value.date()

    if isinstance(value, date):
        return value

    if not isinstance(value, str):
        raise ValueError(f"{field_name} is invalid.")

    try:
        # DatePickerRange may send "YYYY-MM-DD" or "YYYY-MM-DDTHH:MM:SS".
        return date.fromisoformat(value[:10])
    except ValueError as exc:
        raise ValueError(f"{field_name} must use YYYY-MM-DD format.") from exc


def _parse_positive_bigint(value, field_name):
    if value in (None, ""):
        return None

    if isinstance(value, bool):
        raise ValueError(f"{field_name} must be a positive integer.")

    raw_value = str(value).strip()
    if not raw_value.isdigit():
        raise ValueError(f"{field_name} must be a positive integer.")

    parsed_value = int(raw_value)
    if not 1 <= parsed_value <= MAX_BIGINT:
        raise ValueError(f"{field_name} is outside the supported range.")

    return parsed_value


def _normalise_filters(filters):
    """
    Validate types and normalise filter values before passing them to the
    data-access layer. No database queries are made here: all values are sent
    to PostgreSQL as bound parameters, so an unknown value simply matches no rows.
    """
    if filters is None:
        filters = {}

    if not isinstance(filters, dict):
        raise ValueError("The supplied filters are invalid.")

    search = filters.get("search")
    if search not in (None, ""):
        if not isinstance(search, str) or len(search) > MAX_SEARCH_LENGTH:
            raise ValueError(
                f"Search must be text no longer than {MAX_SEARCH_LENGTH} characters."
            )
        if not validate_search(
            search, max_length=MAX_SEARCH_LENGTH, allow_names=True
        ):
            raise ValueError(SEARCH_VALIDATION_MESSAGE)
        search = search.strip() or None
    else:
        search = None

    categories = _normalise_multi(filters.get("categories"), "Category")
    if any(value not in _VALID_CATEGORIES for value in categories):
        raise ValueError("One or more selected categories are invalid.")

    outcomes = _normalise_multi(filters.get("outcomes"), "Result")
    if any(value not in _VALID_OUTCOMES for value in outcomes):
        raise ValueError("One or more selected results are invalid.")

    activities = _normalise_multi(filters.get("activities"), "Activity")
    _validate_text_values(activities, "Activity")

    user_ids = [
        _parse_positive_bigint(user_id, "User")
        for user_id in _normalise_multi(filters.get("user_ids"), "User")
    ]

    start_date = _parse_date(filters.get("start_date"), "Start date")
    end_date = _parse_date(filters.get("end_date"), "End date")
    if start_date and end_date and start_date > end_date:
        raise ValueError("Start date must be earlier than or equal to end date.")

    return {
        "search": search,
        "search_events": actions_labelled(search) if search else [],
        "categories": stored_categories(categories),
        "categories_events": events_in(categories=categories),
        "outcomes": outcomes,
        "outcomes_events": events_in(outcomes=outcomes),
        "known_events": list(AUDIT_EVENTS),
        "activities": activities,
        "user_ids": user_ids,
        "start_date": start_date,
        "end_date": end_date,
    }


def has_active_filters(filters):
    """True when at least one filter value is set."""
    try:
        normalised = _normalise_filters(filters)
    except ValueError:
        return False
    return any(
        value not in (None, "", [])
        for name, value in normalised.items()
        if name != "known_events"
    )


# --------------------------------------------------------------------------
# FORMATTING
# --------------------------------------------------------------------------

_RUN_TODAY_ANSWER = {
    "202": "Run Today was started.",
    "403": "Run Today was refused: it is not allowed or it is disabled.",
    "409": "Run Today was refused: it is already running, or the day has reviewed alerts.",
}


def _describe(record):
    """Description as shown. The Run Today events are stored in technical form; the stored text does not change."""
    action, stored = record.get("event"), record.get("description") or "—"
    if action in ("MUBSIR_RUN_TODAY_REQUESTED", "MUBSIR_RUN_TODAY_REFUSED"):
        code = re.search(r"answered (\d+)", stored)
        return _RUN_TODAY_ANSWER.get(code.group(1), stored) if code else stored
    if action == "MUBSIR_RUN_TODAY_CLEARED":
        m = re.search(r"results of (\S+) deleted.*'alerts': (\d+), 'predictions': (\d+)", stored)
        return f"Results of {m[1]} were cleared before the new analysis ({m[2]} alerts, {m[3]} results)." if m else stored
    if action == "MUBSIR_RUN_TODAY_DONE":
        m = re.search(r"Today: (\S+) recomputed: (\d+) predictions \(High (\d+), Medium (\d+), Low \d+\), (\d+) new", stored)
        return (f"{m[1]} was analysed again: {m[2]} employees, {m[3]} at high risk, {m[4]} suspicious, {m[5]} new alerts."
                if m else stored)
    return stored


def _format_record(record):
    created_at = record.get("created_at")
    ip_value = record.get("ip_address")
    event = record.get("event")
    category = event_category(event, record.get("event_category"))
    outcome = event_outcome(event, record.get("outcome"))

    return {
        "log_id": record.get("log_id"),
        "created_at": (
            created_at.strftime("%Y-%m-%d %H:%M:%S") if created_at else "—"
        ),
        "who": record.get("who") or "—",
        "username": record.get("username") or "",
        "category": category,
        "category_label": category_label(category),
        "event": event or "",
        "event_label": humanize(event),
        "outcome": outcome,
        "outcome_label": OUTCOME_LABELS.get(outcome, outcome),
        "target": record.get("target") or "—",
        "ip_address": str(ip_value) if ip_value else "—",
        "description": _describe(record),
        "user_agent": record.get("user_agent") or "",
    }


# --------------------------------------------------------------------------
# READ API (used by the Audit Logs page)
# --------------------------------------------------------------------------

def get_audit_filter_options(force_refresh=False):
    """
    Dropdown options for the filters. Category comes from the event catalogue
    (no query); the others are cached for FILTER_OPTIONS_TTL_SECONDS.
    """
    now = time.monotonic()

    with _options_lock:
        cached = _options_cache["value"]
        if cached is not None and not force_refresh and now < _options_cache["expires_at"]:
            db_options = cached
        else:
            try:
                db_options = audit_logs_db.fetch_filter_options()
                _options_cache["value"] = db_options
                _options_cache["expires_at"] = now + FILTER_OPTIONS_TTL_SECONDS
            except Exception:
                logger.exception("Failed to load Audit Logs filter options.")
                db_options = cached or {"activities": [], "users": []}

    users = []
    for row in db_options["users"]:
        display_name = row.get("display_name") or "System"
        username = row.get("username")
        label = (
            f"{display_name} ({username})"
            if username and username != display_name
            else display_name
        )
        users.append({"label": label, "value": int(row["id"])})

    return {
        "categories": category_options(),
        "outcomes": outcome_options(),
        "activities": [
            {"label": humanize(value), "value": value}
            for value in db_options["activities"]
        ],
        "users": users,
    }


def get_audit_logs_page(filters=None, before_id=None):
    """
    Return the newest PAGE_SIZE records matching `filters`.

    `before_id` is the log_id of the last row of the previous page; when it is
    given, only older records are returned (keyset pagination).

    Returns {"rows": [...], "has_more": bool, "last_id": int | None}.
    """
    normalised_filters = _normalise_filters(filters)
    parsed_before_id = _parse_positive_bigint(before_id, "Page cursor")

    result = audit_logs_db.fetch_audit_logs_page(
        filters=normalised_filters,
        before_id=parsed_before_id,
        page_size=PAGE_SIZE,
    )

    rows = [_format_record(record) for record in result["rows"]]
    return {
        "rows": rows,
        "has_more": result["has_more"],
        "last_id": rows[-1]["log_id"] if rows else None,
    }


# --------------------------------------------------------------------------
# WRITE API (used by every module that records an audit event)
# --------------------------------------------------------------------------

def _clean_ip(value):
    if not value:
        return None
    try:
        return str(ipaddress.ip_address(str(value).strip()))
    except ValueError:
        return None


def _request_metadata():
    """Client IP and User-Agent of the current HTTP request, if there is one."""
    try:
        from flask import has_request_context, request
    except ImportError:
        return None, None

    if not has_request_context():
        return None, None

    # With the ProxyFix entry point (wsgi.py), request.remote_addr is the
    # real client address forwarded by Nginx, not 127.0.0.1.
    client_ip = _clean_ip(request.remote_addr)
    user_agent = request.headers.get("User-Agent") or None
    if user_agent:
        user_agent = user_agent[:MAX_USER_AGENT_LENGTH]
    return client_ip, user_agent


def _is_loopback(ip_value):
    try:
        return ipaddress.ip_address(ip_value).is_loopback
    except ValueError:
        return False


def log_action(
    user_id,
    action,
    entity_id=None,
    description=None,
    ip_address=None,
    category=None,
    outcome=None,
    user_agent=None,
    conn=None,
):
    """
    Insert one audit event.

    `conn` is the transaction of the audited operation: the operation and its
    record are then saved together, and an error here undoes the operation.
    Only `user_id` and `action` are required. Category and outcome come from
    AUDIT_EVENTS (audit_events.py); IP address and User-Agent come from the
    current request unless they are passed explicitly.
    """
    if not isinstance(action, str) or not action.strip():
        raise ValueError("Audit action is required.")
    action = action.strip()[:MAX_ACTION_LENGTH]

    if action in RETIRED_EVENTS:
        raise ValueError(f"Audit event {action} is no longer written: use the event of the exact reason.")
    if action in NO_ACTOR_EVENTS:
        user_id = None      # nobody is signed in: the account is the target, not the actor

    resolved_category, resolved_outcome = resolve_event(action)

    if category is not None:
        category = getattr(category, "value", category)
        if category not in _VALID_CATEGORIES:
            raise ValueError(f"Unknown audit category: {category!r}")
        resolved_category = category

    if outcome is not None:
        outcome = getattr(outcome, "value", outcome)
        if outcome not in _VALID_OUTCOMES:
            raise ValueError(f"Unknown audit outcome: {outcome!r}")
        resolved_outcome = outcome

    request_ip, request_user_agent = _request_metadata()

    final_ip = _clean_ip(ip_address)
    # Older callers pass request.remote_addr captured before the proxy fix
    # (127.0.0.1) or nothing at all; prefer the real client address.
    if request_ip and (final_ip is None or _is_loopback(final_ip)):
        final_ip = request_ip

    final_user_agent = (user_agent or request_user_agent or None)
    if final_user_agent:
        final_user_agent = str(final_user_agent)[:MAX_USER_AGENT_LENGTH]

    audit_logs_db.insert_audit_log(
        {
            "user_id": user_id,
            "event_category": resolved_category,
            "action": action,
            "outcome": resolved_outcome,
            "entity_id": str(entity_id) if entity_id is not None else None,
            "description": description,
            "ip_address": final_ip,
            "user_agent": final_user_agent,
        },
        conn,
    )


def safe_log_action(
    user_id,
    action,
    entity_id=None,
    description=None,
    ip_address=None,
    category=None,
    outcome=None,
    user_agent=None,
):
    """Non-blocking version of log_action: a failed audit write never breaks the page."""
    try:
        log_action(
            user_id=user_id,
            action=action,
            entity_id=entity_id,
            description=description,
            ip_address=ip_address,
            category=category,
            outcome=outcome,
            user_agent=user_agent,
        )
    except Exception:
        logger.exception("Failed to write audit log for action %r.", action)


def log_unauthorized(page, description):
    """A signed-in user tried an action that their role does not allow."""
    from flask import session

    safe_log_action(
        user_id=session.get("user_id"),
        action="UNAUTHORIZED_ACTION",
        entity_id=page,
        description=description,
    )
