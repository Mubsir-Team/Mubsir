"""
Audit Logs database operations.

This module contains SQL and database I/O only.
It reuses the application's shared SQLAlchemy engine from database.data_access.

Every value reaches PostgreSQL as a bound parameter; no user input is ever
formatted into SQL text.
"""

from sqlalchemy import bindparam, text

from database.data_access import autocommit_engine
from pages.admin.audit_logs.audit_events import Target, events_about


# --------------------------------------------------------------------------
# WRITE
# --------------------------------------------------------------------------

_INSERT = text("""
    INSERT INTO audit_logs (
        user_id,
        event_category,
        action,
        outcome,
        entity_id,
        description,
        ip_address,
        user_agent
    )
    VALUES (
        :user_id,
        :event_category,
        :action,
        :outcome,
        :entity_id,
        :description,
        CAST(:ip_address AS inet),
        :user_agent
    )
""")


def insert_audit_log(event, conn=None):
    """
    Insert one audit event. PostgreSQL generates log_id and created_at.

    With `conn` the event is written in the caller's transaction: the operation
    and its audit record are saved together, or neither of them is.
    """
    if conn is not None:
        conn.execute(_INSERT, event)
        return

    with autocommit_engine.connect() as own:
        own.execute(_INSERT, event)


# --------------------------------------------------------------------------
# WHAT: one event name for one thing
# --------------------------------------------------------------------------

# Old records are never changed in the database. LOGIN_FAILED stood for three
# things and RUN_TODAY_REQUESTED for two; the stored text tells which one it was.
_EVENT_SQL = """
    CASE
        WHEN a.action = 'LOGIN_FAILED' AND strpos(a.description, 'MFA') > 0 THEN 'MFA_FAILED'
        WHEN a.action = 'LOGIN_FAILED' AND strpos(a.description, 'locked') > 0 THEN 'LOGIN_BLOCKED'
        WHEN a.action = 'MUBSIR_RUN_TODAY_REQUESTED'
             AND strpos(a.description, 'answered') > 0
             AND strpos(a.description, 'answered 202') = 0 THEN 'MUBSIR_RUN_TODAY_REFUSED'
        ELSE a.action
    END
"""

# --------------------------------------------------------------------------
# WHO: the account that did it. Nobody is signed in while a sign-in fails.
# --------------------------------------------------------------------------

_ACCOUNT_NAME_SQL = """
    NULLIF(TRIM(u.username), '')
"""

_WHO_SQL = f"""
    CASE
        WHEN a.action = 'LOGIN_FAILED' THEN 'Not signed in'
        WHEN a.user_id IS NOT NULL THEN COALESCE({_ACCOUNT_NAME_SQL}, 'User #' || CAST(a.user_id AS text))
        WHEN a.action IN ('MUBSIR_RUN_TODAY_CLEARED', 'MUBSIR_RUN_TODAY_DONE', 'MUBSIR_RUN_TODAY_FAILED')
            THEN 'Detection system'
        ELSE 'Not signed in'
    END
"""

# --------------------------------------------------------------------------
# ON WHAT: the target, always shown as "type + name"
# --------------------------------------------------------------------------

def _about(target):
    """SQL condition "the event is about this kind of target". The names are constants of the catalogue."""
    return "a.action IN (" + ", ".join(f"'{name}'" for name in events_about(target)) + ")"


_ACCOUNT, _EMPLOYEE, _ALERT, _DAY, _PAGE = (
    _about(target) for target in (Target.ACCOUNT, Target.EMPLOYEE, Target.ALERT, Target.DAY, Target.PAGE)
)

# Old sign-in records have no entity_id: they are about the account in user_id.
_ACCOUNT_ID_SQL = """
    COALESCE(
        a.entity_id,
        CASE WHEN a.action IN ('LOGIN_SUCCESS', 'LOGIN_FAILED', 'LOGOUT') THEN CAST(a.user_id AS text) END
    )
"""

_TARGET_SQL = f"""
    CASE
        WHEN {_ACCOUNT} THEN
            CASE
                WHEN t.id IS NOT NULL
                    THEN 'Account ' || COALESCE(NULLIF(TRIM(t.username), ''), NULLIF(TRIM(t.username), ''), '#' || {_ACCOUNT_ID_SQL})
                WHEN {_ACCOUNT_ID_SQL} IS NOT NULL THEN 'Account #' || {_ACCOUNT_ID_SQL}
                WHEN a.action = 'LOGIN_UNKNOWN_USER' THEN 'No such account'
                ELSE 'Account not recorded'
            END
        WHEN {_EMPLOYEE} THEN
            'Employee ' || COALESCE(e_id.user_id, e_ref.user_id, '#' || a.entity_id || ' (removed)', 'not recorded')
        WHEN {_ALERT} THEN
            'Alert ' || COALESCE(a.entity_id, 'not recorded')
            || CASE WHEN al.alert_id IS NULL THEN ' (older alert, removed)' ELSE '' END
        WHEN {_DAY} THEN
            'Detection day ' || COALESCE(a.entity_id, 'not given')
        WHEN {_PAGE} THEN 'Page ' || COALESCE(a.entity_id, 'not recorded')
        ELSE COALESCE(a.entity_id, '—')
    END
"""

# An employee id is a number. Old "employee viewed" records hold the User ID
# instead (their text starts with "Opened"), and are looked up by User ID.
# Alert numbers were used again after the results were rebuilt: an alert that
# is younger than the record is not the alert of the record.
_FROM = f"""
    FROM audit_logs AS a
    LEFT JOIN "system users auth" AS u
        ON u.id = a.user_id
    LEFT JOIN "system users auth" AS t
        ON {_ACCOUNT}
       AND CAST(t.id AS text) = {_ACCOUNT_ID_SQL}
    LEFT JOIN employee_profiles AS e_id
        ON {_EMPLOYEE}
       AND (a.action <> 'INVESTIGATION_VIEWED' OR strpos(a.description, 'Activity of employee ') = 1)
       AND CAST(e_id.employee_id AS text) = a.entity_id
    LEFT JOIN employee_profiles AS e_ref
        ON a.action = 'INVESTIGATION_VIEWED'
       AND strpos(a.description, 'Opened the activity of employee ') = 1
       AND e_ref.user_id = a.entity_id
    LEFT JOIN mubsir_alerts AS al
        ON {_ALERT}
       AND al.alert_ref = a.entity_id
       AND CAST(al.created_at AS timestamp) <= a.created_at
"""

_SELECT_COLUMNS = f"""
    a.log_id,
    a.created_at,
    {_WHO_SQL} AS who,
    CASE WHEN a.action <> 'LOGIN_FAILED' THEN u.username END AS username,
    a.event_category,
    a.outcome,
    {_EVENT_SQL} AS event,
    {_TARGET_SQL} AS target,
    a.description,
    a.ip_address,
    a.user_agent
"""


# --------------------------------------------------------------------------
# FILTER OPTIONS (cached by the service layer)
# --------------------------------------------------------------------------

def fetch_filter_options():
    """Activities and users that appear in audit_logs."""
    with autocommit_engine.connect() as conn:
        activities = conn.execute(text(f"""
            SELECT DISTINCT {_EVENT_SQL} AS event
            FROM audit_logs AS a
            WHERE a.action IS NOT NULL
            ORDER BY event
        """)).scalars().all()

        users = conn.execute(text(f"""
            SELECT
                u.id,
                {_ACCOUNT_NAME_SQL} AS display_name,
                u.username
            FROM "system users auth" AS u
            WHERE EXISTS (
                SELECT 1 FROM audit_logs AS a
                WHERE a.user_id = u.id AND a.action <> 'LOGIN_FAILED'
            )
            ORDER BY display_name, u.id
        """)).mappings().all()

    return {
        "activities": list(activities),
        "users": [dict(row) for row in users],
    }


# --------------------------------------------------------------------------
# READ
# --------------------------------------------------------------------------

def _escape_like(value):
    return value.replace("!", "!!").replace("%", "!%").replace("_", "!_")


def _build_where(filters):
    """Build SQL predicates using bound parameters only."""
    conditions = []
    params = {}
    expanding = []

    def add(name, values):
        params[name] = list(values)
        expanding.append(name)

    search = filters.get("search")
    if search:
        # One search for who, the target, the Log ID, the IP address, the
        # activity and the details.
        options = [
            f"LOWER({column}) LIKE LOWER(:search) ESCAPE '!'"
            for column in (
                f"({_WHO_SQL})",
                "u.username",
                f"({_TARGET_SQL})",
                "CAST(a.log_id AS text)",
                "host(a.ip_address)",
                "a.description",
            )
        ]
        params["search"] = f"%{_escape_like(search)}%"

        if filters.get("search_events"):
            options.append(f"({_EVENT_SQL}) IN :search_events")
            add("search_events", filters["search_events"])

        conditions.append("(" + " OR ".join(options) + ")")

    # The catalogue decides the category and the result of an event. Stored
    # values are only used for names that are not in the catalogue.
    for name, column in (("categories", "a.event_category"), ("outcomes", "a.outcome")):
        if filters.get(name):
            conditions.append(
                f"(({_EVENT_SQL}) IN :{name}_events"
                f" OR (({_EVENT_SQL}) NOT IN :known_events AND {column} IN :{name}))"
            )
            add(name, filters[name])
            add(f"{name}_events", filters[f"{name}_events"])
            if "known_events" not in params:
                add("known_events", filters["known_events"])

    if filters.get("activities"):
        conditions.append(f"({_EVENT_SQL}) IN :activities")
        add("activities", filters["activities"])

    if filters.get("user_ids"):
        conditions.append("(a.user_id IN :user_ids AND a.action <> 'LOGIN_FAILED')")
        add("user_ids", filters["user_ids"])

    if filters.get("start_date"):
        conditions.append("a.created_at >= :start_date")
        params["start_date"] = filters["start_date"]

    if filters.get("end_date"):
        conditions.append("a.created_at < (CAST(:end_date AS date) + 1)")
        params["end_date"] = filters["end_date"]

    return conditions, params, expanding


def fetch_audit_logs_page(filters, before_id=None, page_size=25):
    """
    Return at most `page_size` rows, newest first.

    Uses keyset pagination on the primary key (log_id < before_id) and asks for
    one extra row only to know whether older records exist. There is no
    COUNT(*) and no OFFSET.
    """
    conditions, params, expanding = _build_where(filters)

    if before_id is not None:
        conditions.append("a.log_id < :before_id")
        params["before_id"] = before_id

    where_clause = "WHERE " + " AND ".join(conditions) if conditions else ""

    statement = text(f"""
        SELECT {_SELECT_COLUMNS}
        {_FROM}
        {where_clause}
        ORDER BY a.log_id DESC
        LIMIT :limit
    """).bindparams(*[bindparam(name, expanding=True) for name in expanding])

    with autocommit_engine.connect() as conn:
        rows = conn.execute(
            statement,
            {**params, "limit": page_size + 1},
        ).mappings().all()

    records = [dict(row) for row in rows]
    return {"rows": records[:page_size], "has_more": len(records) > page_size}
