"""
Insider Management database operations.

SQL and database I/O only, on the application's shared SQLAlchemy engine.
Every value reaches PostgreSQL as a bound parameter; user input is never
formatted into SQL text. Full Name and Email are encrypted before storage and
decrypted only for the rows being returned.

Database exceptions are converted to InsiderDataError without their original
text, because SQLAlchemy/psycopg messages contain parameter values.
"""

import logging
from contextlib import contextmanager

from sqlalchemy import text
from sqlalchemy.exc import IntegrityError, SQLAlchemyError

from components.error_handling import is_database_error
from database.data_access import engine
from database.field_encryption import (
    TOKEN_PREFIX,
    decrypt_field,
    email_index,
    encrypt_field,
    name_index,
    name_words,
    normalise_email,
)


logger = logging.getLogger(__name__)

INITIAL_LIMIT = 15
UNAVAILABLE = "Unavailable"

# Serialises the duplicate checks of concurrent "Add Insider" requests.
_ADD_LOCK_ID = 7_310_442_001

_ENCRYPTED_LIKE = f"{TOKEN_PREFIX}%"

_COLUMNS = """
    e.employee_id,
    e.user_id,
    e.full_name,
    e.email,
    e.department,
    e.account_status
"""

_search_schema_ready = False


class InsiderDataError(Exception):
    """A database operation failed. `connection` marks connectivity problems."""

    def __init__(self, connection=False):
        super().__init__("Insider database operation failed.")
        self.connection = connection


class DuplicateInsiderError(Exception):
    """`field` is the form field whose value already exists."""

    def __init__(self, field):
        super().__init__("Duplicate insider.")
        self.field = field


class MigrationRequiredError(Exception):
    """migrations/002_insider_pii_encryption.sql has not been applied."""


@contextmanager
def _guard(operation):
    """Log database errors without parameter values, then hide the details."""
    try:
        yield
    except SQLAlchemyError as exc:
        logger.error(
            "Insider Management: %s failed (%s, SQLSTATE %s).",
            operation,
            type(exc).__name__,
            getattr(getattr(exc, "orig", None), "sqlstate", None),
        )
        raise InsiderDataError(is_database_error(exc)) from None


def _search_schema_is_ready(conn):
    """Has migration 002 been applied? Remembered once it has."""
    global _search_schema_ready
    if not _search_schema_ready:
        _search_schema_ready = bool(conn.execute(text("""
            SELECT to_regclass('insider_search_index') IS NOT NULL
               AND (
                    SELECT COUNT(*) = 2
                    FROM pg_attribute
                    WHERE attrelid = to_regclass('employee_profiles')
                      AND attname IN ('full_name', 'email')
                      AND atttypid = CAST('text' AS regtype)
                      AND NOT attisdropped
               )
        """)).scalar_one())
    return _search_schema_ready


def _plaintext_rows_remain(conn):
    """
    Are there rows that are not encrypted? Only then may a search term or an
    email be sent to PostgreSQL as readable text; otherwise only its keyed hash
    leaves the application.
    """
    return bool(conn.execute(
        text("""
            SELECT EXISTS (
                SELECT 1 FROM employee_profiles
                WHERE full_name NOT LIKE :encrypted
                   OR email NOT LIKE :encrypted
            )
        """),
        {"encrypted": _ENCRYPTED_LIKE},
    ).scalar_one())


def _readable(value):
    if not value:
        return "—"
    return decrypt_field(value) or UNAVAILABLE


def _to_insider(row):
    """Readable insider record; ciphertext never leaves this module."""
    return {
        "employee_id": row["employee_id"],
        "user_id": row["user_id"] or "—",
        "full_name": _readable(row["full_name"]),
        "email": _readable(row["email"]),
        "department": row["department"] or "—",
        "account_status": row["account_status"],
    }


# --------------------------------------------------------------------------
# READ
# --------------------------------------------------------------------------

def fetch_initial_insiders():
    """The newest INITIAL_LIMIT insiders. PostgreSQL returns no other rows."""
    query = text(f"""
        SELECT {_COLUMNS}
        FROM employee_profiles AS e
        ORDER BY e.employee_id DESC
        LIMIT :limit
    """)
    with _guard("initial load"), engine.connect() as conn:
        rows = conn.execute(query, {"limit": INITIAL_LIMIT}).mappings().all()
    return [_to_insider(row) for row in rows]


_NAME_PLAINTEXT = """(
    e.full_name NOT LIKE :encrypted
    AND regexp_split_to_array(
            lower(normalize(btrim(e.full_name), NFKC)), '[[:space:]]+'
        ) @> CAST(:name_words AS text[])
)"""

_NAME_ENCRYPTED = """(
    e.full_name LIKE :encrypted
    AND e.employee_id IN (
        SELECT s.employee_id
        FROM insider_search_index AS s
        WHERE s.name_hashes @> CAST(:name_hashes AS bytea[])
    )
)"""

_EMAIL_PLAINTEXT = """(
    e.email NOT LIKE :encrypted
    AND lower(btrim(e.email)) = :email
)"""

_EMAIL_ENCRYPTED = """(
    e.email LIKE :encrypted
    AND e.employee_id IN (
        SELECT s.employee_id
        FROM insider_search_index AS s
        WHERE s.email_hash = :email_hash
    )
)"""


def _add_personal_conditions(conn, filters, conditions, params):
    """
    Full Name: every word of the filter must be a word of the name.
    Email: complete address, case-insensitive.

    Encrypted rows are matched through the blind index. Plaintext rows are
    matched directly, and only while such rows exist, so results are complete
    before, during and after the migration.
    """
    index_ready = _search_schema_is_ready(conn)
    plaintext = not index_ready or _plaintext_rows_remain(conn)
    params["encrypted"] = _ENCRYPTED_LIKE

    if filters.get("full_name"):
        options = []
        if index_ready:
            options.append(_NAME_ENCRYPTED)
            params["name_hashes"] = name_index(filters["full_name"])
        if plaintext:
            options.append(_NAME_PLAINTEXT)
            params["name_words"] = name_words(filters["full_name"])
        conditions.append(f"({' OR '.join(options)})")

    if filters.get("email"):
        options = []
        if index_ready:
            options.append(_EMAIL_ENCRYPTED)
            params["email_hash"] = email_index(filters["email"])
        if plaintext:
            options.append(_EMAIL_PLAINTEXT)
            params["email"] = normalise_email(filters["email"])
        conditions.append(f"({' OR '.join(options)})")


def fetch_filtered_insiders(filters):
    """ALL insiders matching every supplied filter (AND), without a LIMIT."""
    conditions = []
    params = {}

    with _guard("filter"), engine.connect() as conn:
        if filters.get("full_name") or filters.get("email"):
            _add_personal_conditions(conn, filters, conditions, params)

        if filters.get("user_id"):
            escaped = (
                filters["user_id"]
                .replace("!", "!!").replace("%", "!%").replace("_", "!_")
            )
            conditions.append("e.user_id ILIKE :user_id ESCAPE '!'")
            params["user_id"] = f"%{escaped}%"

        if filters.get("department"):
            conditions.append("e.department = :department")
            params["department"] = filters["department"]

        if filters.get("account_status"):
            conditions.append("e.account_status = :account_status")
            params["account_status"] = filters["account_status"]

        if not conditions:
            raise ValueError("At least one filter is required.")

        rows = conn.execute(
            text(f"""
                SELECT {_COLUMNS}
                FROM employee_profiles AS e
                WHERE {" AND ".join(conditions)}
                ORDER BY e.employee_id DESC
            """),
            params,
        ).mappings().all()

    return [_to_insider(row) for row in rows]


def fetch_insider(employee_id):
    """One insider, or None."""
    query = text(f"""
        SELECT {_COLUMNS}
        FROM employee_profiles AS e
        WHERE e.employee_id = :employee_id
    """)
    with _guard("single read"), engine.connect() as conn:
        row = conn.execute(
            query, {"employee_id": employee_id}
        ).mappings().one_or_none()
    return _to_insider(row) if row else None


def find_employee_id(user_id):
    """employee_id of a User ID, or None. Audit records name every employee by employee_id."""
    with _guard("employee lookup"), engine.connect() as conn:
        return conn.execute(
            text("SELECT employee_id FROM employee_profiles WHERE user_id = :user_id"),
            {"user_id": user_id},
        ).scalar_one_or_none()


def fetch_departments():
    """Department values in use."""
    with _guard("department list"), engine.connect() as conn:
        return list(conn.execute(text("""
            SELECT DISTINCT department
            FROM employee_profiles
            WHERE btrim(department) <> ''
            ORDER BY department
        """)).scalars())


# --------------------------------------------------------------------------
# WRITE
# --------------------------------------------------------------------------

def _raise_if_duplicate(conn, user_id, email, email_hash):
    duplicate = conn.execute(
        text("""
            SELECT
                EXISTS (
                    SELECT 1 FROM employee_profiles
                    WHERE upper(user_id) = upper(:user_id)
                ) AS user_id,
                EXISTS (
                    SELECT 1 FROM insider_search_index
                    WHERE email_hash = :email_hash
                ) AS email
        """),
        {"user_id": user_id, "email_hash": email_hash},
    ).mappings().one()

    for field in ("user_id", "email"):
        if duplicate[field]:
            raise DuplicateInsiderError(field)

    if _plaintext_rows_remain(conn) and conn.execute(
        text("""
            SELECT EXISTS (
                SELECT 1 FROM employee_profiles
                WHERE email NOT LIKE :encrypted
                  AND lower(btrim(email)) = :email
            )
        """),
        {"email": normalise_email(email), "encrypted": _ENCRYPTED_LIKE},
    ).scalar_one():
        raise DuplicateInsiderError("email")


def insert_insider(user_id, full_name, email, department, audit):
    """
    Insert one Active insider with encrypted Full Name and Email, together with
    its search index entry, in one transaction. Returns the new employee_id.
    audit(conn, employee_id, user_id) records it in the same transaction.
    """
    with _guard("insert"):
        try:
            with engine.begin() as conn:
                if not _search_schema_is_ready(conn):
                    raise MigrationRequiredError

                email_hash = email_index(email)
                conn.execute(
                    text("SELECT pg_advisory_xact_lock(:lock_id)"),
                    {"lock_id": _ADD_LOCK_ID},
                )
                _raise_if_duplicate(conn, user_id, email, email_hash)

                employee_id = conn.execute(
                    text("""
                        INSERT INTO employee_profiles
                            (user_id, full_name, email, department, account_status)
                        VALUES
                            (:user_id, :full_name, :email, :department, 'Active')
                        RETURNING employee_id
                    """),
                    {
                        "user_id": user_id,
                        "full_name": encrypt_field(full_name),
                        "email": encrypt_field(email),
                        "department": department,
                    },
                ).scalar_one()

                conn.execute(
                    text("""
                        INSERT INTO insider_search_index
                            (employee_id, name_hashes, email_hash)
                        VALUES (
                            :employee_id,
                            CAST(:name_hashes AS bytea[]),
                            :email_hash
                        )
                    """),
                    {
                        "employee_id": employee_id,
                        "name_hashes": name_index(full_name),
                        "email_hash": email_hash,
                    },
                )
                audit(conn, employee_id, user_id)
            return employee_id

        except IntegrityError as exc:
            constraint = getattr(
                getattr(exc.orig, "diag", None), "constraint_name", None
            )
            if constraint == "employee_profiles_user_id_key":
                raise DuplicateInsiderError("user_id") from None
            if constraint == "insider_search_index_email_key":
                raise DuplicateInsiderError("email") from None
            raise


def update_account_status(employee_id, new_status, audit):
    """
    Change the status only if it differs. True when a row was updated.
    audit(conn, employee_id, user_id) records it in the same transaction.
    """
    with _guard("status update"), engine.begin() as conn:
        result = conn.execute(
            text("""
                UPDATE employee_profiles
                SET account_status = :new_status
                WHERE employee_id = :employee_id
                  AND account_status <> :new_status
                RETURNING user_id
            """),
            {"new_status": new_status, "employee_id": employee_id},
        ).one_or_none()

        if result is None:
            return False

        audit(conn, employee_id, result.user_id)
    return True
