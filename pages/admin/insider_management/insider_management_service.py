"""
Insider Management service layer.

Authorization, server-side validation and auditing. SQL belongs in
database.insider_management_data_access. Every operation checks the current
role in the database, so it stays protected if a callback is triggered directly.
"""

import logging
import threading
import time

from flask import session

from database import insider_management_data_access as insiders_db
from database.data_access import is_admin
from database.field_encryption import FieldEncryptionError
from input_validation import (
    MAX_FULL_NAME_LENGTH,
    validate_choice,
    validate_email,
    validate_full_name,
    validate_integer,
    validate_user_id,
)
from pages.admin.audit_logs.audit_logs_service import log_action


logger = logging.getLogger(__name__)

ACCOUNT_STATUSES = ("Active", "Inactive")
INITIAL_LIMIT = insiders_db.INITIAL_LIMIT
MAX_BIGINT = 9_223_372_036_854_775_807

# Order used for form values and their error messages.
FILTER_FIELDS = ("full_name", "email", "user_id", "department", "account_status")
FORM_FIELDS = ("user_id", "full_name", "email", "department")

FIELD_LABELS = {
    "full_name": "Full Name",
    "email": "Email",
    "user_id": "User ID",
    "department": "Department",
    "account_status": "Account Status",
}

INVALID_MESSAGES = {
    "full_name": (
        "Use letters, spaces, hyphens or apostrophes "
        f"(maximum {MAX_FULL_NAME_LENGTH} characters)."
    ),
    "email": "Invalid email format.",
    "user_id": "Use letters, numbers, hyphens or underscores only (maximum 50).",
    "department": "Select a department from the list.",
    "account_status": "Select Active or Inactive.",
}

DUPLICATE_MESSAGES = {
    "user_id": "An insider with this User ID already exists.",
    "email": "An insider with this email already exists.",
}

DEPARTMENTS_TTL_SECONDS = 300
_departments_cache = {"value": None, "expires_at": 0.0}
_departments_lock = threading.Lock()


class InsiderAccessDenied(Exception):
    """The current user is not an authorized Administrator."""


class InsiderValidationError(Exception):
    """`errors` maps field names to messages; `message` is a general message."""

    def __init__(self, errors=None, message=""):
        super().__init__("Invalid Insider Management input.")
        self.errors = errors or {}
        self.message = message


def require_admin():
    if not is_admin():
        raise InsiderAccessDenied


def error_message(error):
    """User-facing text. Internal details are logged, never returned."""
    if isinstance(error, InsiderAccessDenied):
        return "Administrator access required."
    if isinstance(error, insiders_db.MigrationRequiredError):
        logger.error("Add Insider needs migration 002_insider_pii_encryption.")
        return (
            "Adding insiders is unavailable until the pending database update "
            "is applied. Please contact the administrator."
        )
    if isinstance(error, FieldEncryptionError):
        return (
            "Personal information could not be protected, so the operation was "
            "stopped. Please contact the administrator."
        )
    if isinstance(error, insiders_db.InsiderDataError):
        if error.connection:
            return (
                "We are temporarily unable to connect to the database. "
                "Please try again shortly."
            )
        return "Unable to complete the operation. Please try again."

    logger.error(
        "Unexpected Insider Management error.",
        exc_info=(type(error), error, error.__traceback__),
    )
    return (
        "A system error occurred. Please contact the administrator "
        "if the problem persists."
    )


# --------------------------------------------------------------------------
# VALIDATION
# --------------------------------------------------------------------------

def get_departments():
    """Departments that exist in the database (cached; changes are rare)."""
    with _departments_lock:
        now = time.monotonic()
        if _departments_cache["value"] is None or now >= _departments_cache["expires_at"]:
            _departments_cache["value"] = insiders_db.fetch_departments()
            _departments_cache["expires_at"] = now + DEPARTMENTS_TTL_SECONDS
        return list(_departments_cache["value"])


def _is_valid(field, value):
    if field == "full_name":
        return validate_full_name(value)
    if field == "email":
        return validate_email(value)
    if field == "user_id":
        return validate_user_id(value)
    if field == "department":
        return validate_choice(value, get_departments())
    return validate_choice(value, ACCOUNT_STATUSES)


SEARCH_VALIDATION_MESSAGE = (
    "Some of these characters cannot be used in a search. "
    "Please try letters and numbers."
)


def _validate(values, fields, required, search_fields=False):
    if not isinstance(values, dict):
        raise InsiderValidationError(message="The submitted values are invalid.")

    clean, errors = {}, {}
    for field in fields:
        value = values.get(field)
        if isinstance(value, str):
            value = value.strip()
        if value in (None, ""):
            if required:
                errors[field] = f"{FIELD_LABELS[field]} is required."
        elif not _is_valid(field, value):
            if search_fields and field in ("full_name", "user_id"):
                errors[field] = SEARCH_VALIDATION_MESSAGE
            else:
                errors[field] = INVALID_MESSAGES[field]
        else:
            clean[field] = value

    if errors:
        raise InsiderValidationError(errors)
    if "full_name" in clean:
        clean["full_name"] = " ".join(clean["full_name"].split())
    return clean


def _validate_employee_id(employee_id):
    if not isinstance(employee_id, int) or not validate_integer(
        employee_id, minimum=1, maximum=MAX_BIGINT
    ):
        raise InsiderValidationError(message="Invalid insider selected.")


def _validate_status(status):
    if not validate_choice(status, ACCOUNT_STATUSES):
        raise InsiderValidationError(message="Invalid account status.")


# --------------------------------------------------------------------------
# READ
# --------------------------------------------------------------------------

def get_initial_insiders():
    require_admin()
    return insiders_db.fetch_initial_insiders()


def apply_filters(values):
    """Validate and run the filters. Returns (clean filters, ALL matches)."""
    require_admin()
    # Search filters show the shared search-validation message for invalid
    # Full Name / User ID characters. Add Insider keeps its field-specific rules.
    filters = _validate(
        values, FILTER_FIELDS, required=False, search_fields=True
    )
    if not filters:
        raise InsiderValidationError(
            message="Enter at least one filter before selecting Apply Filters."
        )
    return filters, insiders_db.fetch_filtered_insiders(filters)


def get_current_view(applied_filters):
    """Reload what is displayed: the applied filters, or the first records."""
    if applied_filters:
        return apply_filters(applied_filters)[1]
    return get_initial_insiders()


def get_insider(employee_id):
    require_admin()
    _validate_employee_id(employee_id)
    insider = insiders_db.fetch_insider(employee_id)
    if insider is None:
        raise InsiderValidationError(message="Insider not found.")
    return insider


# --------------------------------------------------------------------------
# WRITE
# --------------------------------------------------------------------------

def _audit(action, what):
    """
    Records the operation in its own transaction: both are saved, or neither.
    The employee is named by User ID; names and e-mails stay encrypted.
    """
    def record(conn, employee_id, employee_user_id):
        log_action(
            user_id=session.get("user_id"),
            action=action,
            entity_id=employee_id,
            description=f"Employee {employee_user_id} {what}.",
            conn=conn,
        )

    return record


def add_insider(values):
    """Validate and insert one insider; the data layer always sets Active."""
    require_admin()
    clean = _validate(values, FORM_FIELDS, required=True)
    # Every existing User ID is upper case and other tables are keyed on it.
    clean["user_id"] = clean["user_id"].upper()

    try:
        employee_id = insiders_db.insert_insider(
            **clean, audit=_audit("INSIDER_ADDED", "was added with Active status")
        )
    except insiders_db.DuplicateInsiderError as exc:
        raise InsiderValidationError(
            {exc.field: DUPLICATE_MESSAGES[exc.field]}
        ) from None

    return employee_id


def prepare_status_change(employee_id):
    """
    Read the insider before asking for confirmation. The new status is decided
    here from the stored one, never by the browser.
    """
    insider = get_insider(employee_id)
    new_status = "Inactive" if insider["account_status"] == "Active" else "Active"
    return insider, new_status


def change_status(employee_id, new_status):
    """Returns (insider after the change, whether this call changed it)."""
    require_admin()
    _validate_employee_id(employee_id)
    _validate_status(new_status)

    audit = (
        _audit("INSIDER_ACCOUNT_ACTIVATED", "was activated")
        if new_status == "Active"
        else _audit("INSIDER_ACCOUNT_DEACTIVATED", "was deactivated")
    )
    changed = insiders_db.update_account_status(employee_id, new_status, audit)

    insider = insiders_db.fetch_insider(employee_id)
    if insider is None:
        raise InsiderValidationError(message="Insider not found.")
    return insider, changed
