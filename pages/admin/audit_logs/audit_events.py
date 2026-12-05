"""
Audit event catalogue: the single place where audit events are defined.

A record answers four questions, each with one column:

    user_id     WHO did it. Empty when nobody is signed in, or when the detection system did it.
    action      WHAT happened. One event name for one thing.
    entity_id   TO WHICH one. The action tells what it is an id of (Target).
    outcome     Did it succeed (SUCCESS), or was it refused / did it fail (FAILURE).

event_category is the area the action belongs to.

To add an event, add one line to AUDIT_EVENTS and one to ACTION_LABELS.
"""

import logging
import re
from dataclasses import dataclass
from enum import Enum


logger = logging.getLogger(__name__)


class Target(str, Enum):
    """What the entity_id of an event is an id of. Each event has exactly one."""

    ACCOUNT = "Account"             # id of "system users auth"
    EMPLOYEE = "Employee"           # employee_profiles.employee_id
    ALERT = "Alert"                 # alert_ref, for example ALT-0007
    DAY = "Detection day"           # YYYY-MM-DD
    PAGE = "Page"                   # address of the page, for example /admin/users


class AuditCategory(str, Enum):
    AUTHENTICATION = "AUTHENTICATION"
    ACCESS_CONTROL = "ACCESS_CONTROL"
    USER_MANAGEMENT = "USER_MANAGEMENT"
    INSIDER_MANAGEMENT = "INSIDER_MANAGEMENT"
    ALERT_MANAGEMENT = "ALERT_MANAGEMENT"
    SYSTEM = "SYSTEM"


# The one classification shown to people. Each activity belongs to exactly one category.
CATEGORY_LABELS = {
    AuditCategory.AUTHENTICATION: "Authentication",
    AuditCategory.ACCESS_CONTROL: "Access Control",
    AuditCategory.USER_MANAGEMENT: "Account Management",
    AuditCategory.INSIDER_MANAGEMENT: "Employee Management",
    AuditCategory.ALERT_MANAGEMENT: "Alert Management",
    AuditCategory.SYSTEM: "Detection Runs",
}


class AuditOutcome(str, Enum):
    SUCCESS = "SUCCESS"
    FAILURE = "FAILURE"


OUTCOME_LABELS = {"SUCCESS": "Success", "FAILURE": "Failed"}


@dataclass(frozen=True)
class AuditEventType:
    category: AuditCategory
    target: Target
    outcome: AuditOutcome = AuditOutcome.SUCCESS


def _event(category, target, outcome=AuditOutcome.SUCCESS):
    return AuditEventType(category=category, target=target, outcome=outcome)


_FAIL = AuditOutcome.FAILURE
C = AuditCategory
T = Target


# --------------------------------------------------------------------------
# EVENT CATALOGUE: only events that are really written.
# --------------------------------------------------------------------------
AUDIT_EVENTS = {
    # Signing in. Each reason for a refusal is its own event.
    "LOGIN_SUCCESS": _event(C.AUTHENTICATION, T.ACCOUNT),
    "LOGIN_PASSWORD_FAILED": _event(C.AUTHENTICATION, T.ACCOUNT, _FAIL),
    "LOGIN_UNKNOWN_USER": _event(C.AUTHENTICATION, T.ACCOUNT, _FAIL),
    "LOGIN_INACTIVE_ACCOUNT": _event(C.AUTHENTICATION, T.ACCOUNT, _FAIL),
    "LOGIN_BLOCKED": _event(C.AUTHENTICATION, T.ACCOUNT, _FAIL),
    "ACCOUNT_LOCKED": _event(C.AUTHENTICATION, T.ACCOUNT, _FAIL),
    "MFA_FAILED": _event(C.AUTHENTICATION, T.ACCOUNT, _FAIL),
    "MFA_SETUP_FAILED": _event(C.AUTHENTICATION, T.ACCOUNT, _FAIL),
    "MFA_SETUP_COMPLETED": _event(C.AUTHENTICATION, T.ACCOUNT),
    "LOGOUT": _event(C.AUTHENTICATION, T.ACCOUNT),

    # Access control
    "ACCESS_DENIED": _event(C.ACCESS_CONTROL, T.PAGE, _FAIL),
    "UNAUTHORIZED_ACTION": _event(C.ACCESS_CONTROL, T.PAGE, _FAIL),

    # Accounts
    "SIGNUP": _event(C.USER_MANAGEMENT, T.ACCOUNT),
    "SIGNUP_REQUEST_APPROVED": _event(C.USER_MANAGEMENT, T.ACCOUNT),
    "SIGNUP_REQUEST_REJECTED": _event(C.USER_MANAGEMENT, T.ACCOUNT),

    # Insiders
    "INSIDER_ADDED": _event(C.INSIDER_MANAGEMENT, T.EMPLOYEE),
    "INSIDER_ACCOUNT_ACTIVATED": _event(C.INSIDER_MANAGEMENT, T.EMPLOYEE),
    "INSIDER_ACCOUNT_DEACTIVATED": _event(C.INSIDER_MANAGEMENT, T.EMPLOYEE),

    # Alerts
    "ALERT_REVIEW_STARTED": _event(C.ALERT_MANAGEMENT, T.ALERT),
    "ALERT_REVIEW_COMPLETED": _event(C.ALERT_MANAGEMENT, T.ALERT),
    "INVESTIGATION_VIEWED": _event(C.ALERT_MANAGEMENT, T.EMPLOYEE),

    # Detection system. CLEARED, DONE and FAILED are written by the detection API.
    "MUBSIR_RUN_TODAY_REQUESTED": _event(C.SYSTEM, T.DAY),
    "MUBSIR_RUN_TODAY_REFUSED": _event(C.SYSTEM, T.DAY, _FAIL),
    "MUBSIR_RUN_TODAY_UNREACHABLE": _event(C.SYSTEM, T.DAY, _FAIL),
    "MUBSIR_RUN_TODAY_CLEARED": _event(C.SYSTEM, T.DAY),
    "MUBSIR_RUN_TODAY_DONE": _event(C.SYSTEM, T.DAY),
    "MUBSIR_RUN_TODAY_FAILED": _event(C.SYSTEM, T.DAY, _FAIL),
    "MUBSIR_DEMO_DAY_RESET": _event(C.SYSTEM, T.DAY),
    "MUBSIR_DEMO_DAY_RESET_FAILED": _event(C.SYSTEM, T.DAY, _FAIL),

    # Old records only. LOGIN_FAILED stood for several things and is no longer written;
    # the Audit Logs page shows the old records under the event they really were.
    "LOGIN_FAILED": _event(C.AUTHENTICATION, T.ACCOUNT, _FAIL),
}

# Events that can no longer be written.
RETIRED_EVENTS = {"LOGIN_FAILED"}

# Nobody is signed in while these happen, so they have a target but no actor.
NO_ACTOR_EVENTS = {
    "LOGIN_PASSWORD_FAILED", "LOGIN_UNKNOWN_USER", "LOGIN_INACTIVE_ACCOUNT", "LOGIN_BLOCKED",
    "ACCOUNT_LOCKED", "MFA_FAILED", "MFA_SETUP_FAILED", "MFA_SETUP_COMPLETED", "SIGNUP",
}

ACTION_LABELS = {
    "LOGIN_SUCCESS": "Signed in",
    "LOGIN_PASSWORD_FAILED": "Wrong password",
    "LOGIN_UNKNOWN_USER": "Unknown username",
    "LOGIN_INACTIVE_ACCOUNT": "Sign-in to inactive account",
    "LOGIN_BLOCKED": "Sign-in while locked",
    "ACCOUNT_LOCKED": "Account locked",
    "MFA_FAILED": "Wrong MFA code",
    "MFA_SETUP_FAILED": "MFA setup failed",
    "MFA_SETUP_COMPLETED": "MFA setup completed",
    "LOGOUT": "Signed out",
    "ACCESS_DENIED": "Page access denied",
    "UNAUTHORIZED_ACTION": "Action not allowed",
    "SIGNUP": "Registration submitted",
    "SIGNUP_REQUEST_APPROVED": "Registration approved",
    "SIGNUP_REQUEST_REJECTED": "Registration rejected",
    "INSIDER_ADDED": "Employee added",
    "INSIDER_ACCOUNT_ACTIVATED": "Employee activated",
    "INSIDER_ACCOUNT_DEACTIVATED": "Employee deactivated",
    "ALERT_REVIEW_STARTED": "Alert review started",
    "ALERT_REVIEW_COMPLETED": "Alert review completed",
    "INVESTIGATION_VIEWED": "Employee activity viewed",
    "MUBSIR_RUN_TODAY_REQUESTED": "Run Today started",
    "MUBSIR_RUN_TODAY_REFUSED": "Run Today refused",
    "MUBSIR_RUN_TODAY_UNREACHABLE": "Run Today not reachable",
    "MUBSIR_RUN_TODAY_CLEARED": "Run Today: old results cleared",
    "MUBSIR_RUN_TODAY_DONE": "Run Today completed",
    "MUBSIR_RUN_TODAY_FAILED": "Run Today failed",
    "MUBSIR_DEMO_DAY_RESET": "Run Today: demo-day reviews reset",
    "MUBSIR_DEMO_DAY_RESET_FAILED": "Run Today: demo-day reset failed",
    "LOGIN_FAILED": "Sign-in failed (old record)",
}


# --------------------------------------------------------------------------
# Names that are not in the catalogue (old free-text records).
# --------------------------------------------------------------------------
_CATEGORY_RULES = (
    (C.ACCESS_CONTROL, re.compile(r"ACCESS.?DENIED|UNAUTHORI|FORBIDDEN|PERMISSION|PRIVILEGE", re.I)),
    (C.AUTHENTICATION, re.compile(r"LOGIN|LOGOUT|LOG.IN|LOG.OUT|SIGN.?IN|SIGN.?OUT|SIGN.?UP|REGISTER|MFA|TFA|2FA|OTP|TOTP|PASSWORD|SESSION|AUTHENTICAT", re.I)),
    (C.INSIDER_MANAGEMENT, re.compile(r"INSIDER|EMPLOYEE", re.I)),
    (C.USER_MANAGEMENT, re.compile(r"USER|ROLE|ACCOUNT", re.I)),
    (C.ALERT_MANAGEMENT, re.compile(r"ALERT|ASSESS|INVESTIGAT", re.I)),
)

_FAILURE_RULE = re.compile(r"FAIL|DENIED|BLOCK|INVALID|REJECT|ERROR|LOCKED|UNAUTHORI|FORBIDDEN", re.I)

# Categories that are no longer used, and the category their records belong to now.
OLD_CATEGORIES = {"INVESTIGATION": AuditCategory.ALERT_MANAGEMENT.value}

_warned_actions = set()


def resolve_event(action):
    """Return (category, outcome) for an event name."""
    event = AUDIT_EVENTS.get(action)
    if event is not None:
        return event.category.value, event.outcome.value

    if action not in _warned_actions:
        _warned_actions.add(action)
        logger.warning("Audit action %r is not registered in AUDIT_EVENTS.", action)

    category = C.SYSTEM
    for rule_category, pattern in _CATEGORY_RULES:
        if pattern.search(action or ""):
            category = rule_category
            break

    outcome = AuditOutcome.FAILURE if _FAILURE_RULE.search(action or "") else AuditOutcome.SUCCESS
    return category.value, outcome.value


def event_category(event, stored):
    """The catalogue decides, so one event is never shown in two categories."""
    if event not in AUDIT_EVENTS and stored:
        return OLD_CATEGORIES.get(stored, stored)
    return resolve_event(event)[0]


def event_outcome(event, stored):
    if event not in AUDIT_EVENTS and stored:
        return stored
    return resolve_event(event)[1]


def events_in(categories=(), outcomes=()):
    """Events of the selected categories or of the selected outcomes."""
    return [
        name for name, event in AUDIT_EVENTS.items()
        if event.category.value in categories or event.outcome.value in outcomes
    ]


def stored_categories(selected):
    """Every stored code that belongs to the selected categories."""
    return list(selected) + [old for old, now in OLD_CATEGORIES.items() if now in selected]


def category_options():
    return [
        {"label": CATEGORY_LABELS[category], "value": category.value}
        for category in AuditCategory
    ]


def outcome_options():
    return [{"label": label, "value": value} for value, label in OUTCOME_LABELS.items()]


def category_label(code):
    try:
        return CATEGORY_LABELS[AuditCategory(code)]
    except ValueError:
        return humanize(code)


_SNAKE_CASE = re.compile(r"^[A-Z0-9_]+$")
_ACRONYMS = {"MFA", "TFA", "2FA", "OTP", "IP", "ID"}


def actions_labelled(search):
    """Events whose shown name contains the search text."""
    wanted = search.casefold()
    return [action for action in AUDIT_EVENTS if wanted in humanize(action).casefold()]


def humanize(value):
    """The name shown on the page. Free-text values are returned unchanged."""
    if not value:
        return "—"
    if value in ACTION_LABELS:
        return ACTION_LABELS[value]
    if _SNAKE_CASE.match(value):
        words = [word if word in _ACRONYMS else word.lower() for word in value.split("_") if word]
        text = " ".join(words)
        return text[:1].upper() + text[1:]
    return value


def events_about(target):
    """Events whose entity_id is an id of this kind of target."""
    return [name for name, event in AUDIT_EVENTS.items() if event.target is target]
