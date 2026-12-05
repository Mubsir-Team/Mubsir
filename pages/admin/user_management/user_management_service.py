
from auth.tfa.tfa_service import MFA_STATUSES
from pages.admin.audit_logs.audit_logs_service import log_action
from pages.admin.user_management.user_management_data_access import (
    approve_signup_request,
    load_requests,
    load_users,
    reject_signup_request,
)
from input_validation import validate_choice, validate_integer, validate_search
from database.system_user_personal_data import decrypt_user_row


SEARCH_MAX_LENGTH = 25
USERS_PAGE_SIZE = 10

ACCOUNT_STATES = ("Active", "Inactive")
REGISTRATION_STATUSES = ("Pending", "Active", "Rejected", "Suspended")
USER_ROLES = ("Administrator", "Security Analyst")

# Values available in the System Users filter controls. These are deliberately
# narrower than the complete database/service status sets: existing records
# with hidden statuses remain visible in the table.
USER_FILTER_REGISTRATION_STATUSES = tuple(
    status for status in REGISTRATION_STATUSES
    if status not in ("Pending", "Suspended")
)
USER_FILTER_MFA_STATUSES = tuple(
    status for status in MFA_STATUSES
    if status not in ("DISABLED", "RESET_REQUIRED")
)

# Structured filters: the only values each one accepts.
USER_FILTER_CHOICES = {
    "account_state": ACCOUNT_STATES,
    "mfa_status": USER_FILTER_MFA_STATUSES,
    "status": USER_FILTER_REGISTRATION_STATUSES,
    "role": USER_ROLES,
}
USER_FILTERS = (*USER_FILTER_CHOICES, "username", "full_name")

# Sortable columns and their fixed SQL expressions. A value received from the
# browser is only ever used to look up an entry here.
USER_SORT_COLUMNS = {
    "username": ("LOWER(username)",),
    "full_name": ("LOWER(full_name)",),
    "email": ("LOWER(email)",),
    "role": ("role",),
    "account_state": (
        "CASE WHEN is_active = 1 THEN 'Active' ELSE 'Inactive' END",
    ),
    "status": ("status",),
    "mfa_status": ("mfa_status",),
    "created_at": ("created_at",),
}
DEFAULT_USERS_VIEW = {"sort": "created_at", "direction": "desc", "page": 1}


def _contains(value):
    """LIKE pattern for a partial match; wildcards are matched literally."""
    escaped = value.replace("!", "!!").replace("%", "!%").replace("_", "!_")
    return f"%{escaped}%"


def _add_word_conditions(expression, value, prefix, conditions, params):
    """Every word of the search must be found, in any order and any case."""
    for number, word in enumerate(value.split()):
        name = f"{prefix}_{number}"
        conditions.append(f"{expression} ILIKE :{name} ESCAPE '!'")
        params[name] = _contains(word)


def format_created_at(value):
    """Format dates for display without changing database values."""

    if not value:
        return "—"

    if hasattr(value, "strftime"):
        return value.strftime("%d %b %Y, %I:%M %p")

    return str(value)


def format_mfa_status(value):
    """Convert database MFA values into readable labels."""

    if not value:
        return "—"

    labels = {
        "ENABLED": "Enabled",
        "PENDING_SETUP": "Pending Setup",
        "DISABLED": "Disabled",
    }

    normalized = str(value).strip().upper()

    return labels.get(
        normalized,
        str(value).replace("_", " ").title()
    )


def get_user_filters_validation_message(filters):
    """Return a user-friendly explanation when a users filter is invalid."""
    for field, choices in USER_FILTER_CHOICES.items():
        value = filters.get(field)
        if value not in (None, "") and not validate_choice(value, choices):
            return "Please select one of the listed filter options."

    return get_search_validation_message(
        filters.get("username")
    ) or get_search_validation_message(filters.get("full_name"))


def clean_users_view(view):
    """Sorting and page requested by the browser; anything invalid is replaced."""
    clean = dict(DEFAULT_USERS_VIEW)

    if not isinstance(view, dict):
        return clean

    if validate_choice(view.get("sort"), USER_SORT_COLUMNS):
        clean["sort"] = view["sort"]

    if validate_choice(view.get("direction"), ("asc", "desc")):
        clean["direction"] = view["direction"]

    page = view.get("page")
    if isinstance(page, int) and validate_integer(page, minimum=1):
        clean["page"] = page

    return clean


def paginate_users(users, page):
    """Return (users on the page, page number, number of pages)."""
    pages = max(1, -(-len(users) // USERS_PAGE_SIZE))
    page = min(max(page, 1), pages)
    start = (page - 1) * USERS_PAGE_SIZE

    return users[start:start + USERS_PAGE_SIZE], page, pages


def _user_conditions(filters):
    """Fixed SQL fragments for the filters, and the parameters they use."""
    conditions = ["TRUE"]
    params = {}

    if filters.get("account_state"):
        conditions.append("is_active = 1" if filters["account_state"] == "Active" else "is_active <> 1")

    if filters.get("mfa_status"):
        conditions.append("UPPER(BTRIM(mfa_status)) = :mfa_status")
        params["mfa_status"] = filters["mfa_status"]

    for field in ("status", "role"):
        if filters.get(field):
            conditions.append(f"{field} = :{field}")
            params[field] = filters[field]

    _add_word_conditions("username", filters.get("username") or "", "username", conditions, params)
    return conditions, params


def _has_all_words(text, words):
    """Every word of the search is in the text, in any order and any case (full names are encrypted, so this
    filter runs after decryption)."""
    text = text.casefold()
    return all(word.casefold() in text for word in words)


def _user_entry(row):
    """One row of the table, and the values it is sorted by."""
    name = row.get("full_name") or ""
    email = row.get("email") or ""
    state = "Active" if row["is_active"] in (1, True) else "Inactive"
    mfa_status = format_mfa_status(row["mfa_status"])
    return {
        "user_id": row["id"],
        "username": row["username"] or "—",
        "full_name": name or "—",
        "email": email or "—",
        "role": row["role"] or "—",
        "status": row["status"] or "—",
        "account_state": state,
        "mfa_status": mfa_status,
        "created_at": format_created_at(row["created_at"]),
    }, {
        "username": (row["username"] or "").casefold(),
        "full_name": name.casefold(),
        "email": email.casefold(),
        "role": (row["role"] or "").casefold(),
        "account_state": state,
        "status": (row["status"] or "").casefold(),
        "mfa_status": mfa_status.casefold(),
        "created_at": row["created_at"] or "",
    }


def get_system_users(filters=None, view=None):
    """Filter and sort System Users after decrypting personal fields."""
    filters = filters or {}
    if get_user_filters_validation_message(filters):
        return None

    conditions, params = _user_conditions(filters)
    name_words = (filters.get("full_name") or "").split()

    entries = []
    for raw in load_users(conditions, params, "id ASC"):
        row = decrypt_user_row(raw)
        if name_words and not _has_all_words(row.get("full_name") or "", name_words):
            continue
        entries.append(_user_entry(row))

    view = clean_users_view(view)
    entries.sort(key=lambda entry: entry[1][view["sort"]], reverse=view["direction"] == "desc")
    return [user for user, _ in entries]


def get_pending_requests(search=None):
    """Search pending System Users requests after decryption."""
    result = get_pending_requests_with_total(search)
    return None if result is None else result[0]


def get_pending_requests_with_total(search=None):
    """(requests matching the search, number of all pending requests) from one database read."""
    if get_pending_requests_validation_message(search):
        return None

    rows = load_requests(
        ["status = 'Pending'", "is_active = 0"],
        {},
    )

    words = (search or "").casefold().split()
    requests = []

    for raw in rows:
        row = decrypt_user_row(raw)

        searchable = " ".join(
            str(row.get(field) or "")
            for field in (
                "full_name", "first_name", "middle_name",
                "last_name", "email",
            )
        ).casefold()

        if all(word in searchable for word in words):
            requests.append({
                "user_id": row["id"],
                "full_name": row.get("full_name") or "—",
                "email": row.get("email") or "—",
                "created_at": format_created_at(row["created_at"]),
            })

    return requests, len(rows)

def get_account_security_summary(users):

    total_users = len(users)

    active_accounts = sum(
        user["account_state"] == "Active"
        for user in users
    )

    inactive_accounts = sum(
        user["account_state"] == "Inactive"
        for user in users
    )

    enabled_mfa = sum(
        user["mfa_status"] == "Enabled"
        for user in users
    )

    pending_mfa = sum(
        user["mfa_status"] == "Pending Setup"
        for user in users
    )

    return {
        "total_users": total_users,
        "active_accounts": active_accounts,
        "inactive_accounts": inactive_accounts,
        "enabled_mfa": enabled_mfa,
        "pending_mfa": pending_mfa,
    }


def get_search_validation_message(search=None):
    """Return a user-friendly explanation when a search text is invalid."""
    if validate_search(
        search, max_length=SEARCH_MAX_LENGTH, allow_names=True
    ):
        return None

    if isinstance(search, str) and len(search.strip()) > SEARCH_MAX_LENGTH:
        return "Your search is too long. Please try a shorter one."

    return (
        "Some of these characters cannot be used in a search. "
        "Please try letters and numbers."
    )


def get_pending_requests_validation_message(search=None):
    """Return a user-friendly explanation when a pending-request search is invalid."""
    return get_search_validation_message(search)


def decide_request(action, user_id, admin_id):
    """
    Approve or reject a registration request. True when this call did it.

    The decision and its audit record are saved in one transaction.
    """
    def record(conn, event, description):
        log_action(
            user_id=admin_id,
            action=event,
            entity_id=user_id,
            description=description,
            conn=conn,
        )

    if action == "approve":
        return approve_signup_request(
            user_id,
            lambda conn, full_name, username: record(
                conn,
                "SIGNUP_REQUEST_APPROVED",
                f"Registration request of {full_name} was approved. Username {username}.",
            ),
        )

    if action == "reject":
        return reject_signup_request(
            user_id,
            lambda conn, full_name: record(
                conn,
                "SIGNUP_REQUEST_REJECTED",
                f"Registration request of {full_name} was rejected.",
            ),
        )

    return False
