
from datetime import datetime, timedelta

from sqlalchemy import text

from database.data_access import autocommit_engine
from input_validation import validate_username
from auth.services.password_utils import verify_password, hash_password
from database.system_user_personal_data import decrypt_user_row


# Control 8: lock after 5 consecutive failed logins for 15 minutes. Every further
# lockout before the next successful login lasts 30 minutes. The number of
# lockouts is kept in account_lockout_count.
MAX_LOGIN_ATTEMPTS = 5
FIRST_LOCKOUT_MINUTES = 15
REPEAT_LOCKOUT_MINUTES = 30


def login_result(status, message, **extra):
    return {
        "status": status,
        "message": message,
        **extra,
    }


def locked_result(locked_until):
    # Minutes still to wait, rounded up.
    remaining = (locked_until - datetime.now()).total_seconds()
    minutes = max(1, int(-(-remaining // 60)))
    unit = "minute" if minutes == 1 else "minutes"

    return login_result(
        "locked",
        f"Account locked until {locked_until:%H:%M}. Time left: {minutes} {unit}.",
        locked_until=locked_until,
        minutes=minutes,
    )


def refused(reason, account_id, result):
    """Why the sign-in was refused, for the audit log only. The message shown does not change."""
    return {**result, "reason": reason, "account_id": account_id}


INVALID = "Invalid username or password."

_ACTIVE_AND_UNLOCKED = """
              AND is_active = 1
              AND status = 'Active'
              AND (
                  locked_until IS NULL
                  OR locked_until <= :now
              )"""

_SELECT_USER = """
        SELECT
            id,
            full_name,
            username,
            email,
            password_hash,
            role,
            status,
            is_active,
            mfa_secret,
            mfa_status,
            failed_login_attempts,
            locked_until
        FROM "system users auth"
        WHERE LOWER(username) = LOWER(:username)
    """

_RECORD_FAILED_LOGIN = """
        UPDATE "system users auth"
        SET
            failed_login_attempts =
                CASE
                    WHEN locked_until IS NOT NULL
                         AND locked_until <= :now
                    THEN 1
                    ELSE COALESCE(failed_login_attempts, 0) + 1
                END,

            locked_until =
                CASE
                    WHEN (
                        CASE
                            WHEN locked_until IS NOT NULL
                                 AND locked_until <= :now
                            THEN 1
                            ELSE COALESCE(failed_login_attempts, 0) + 1
                        END
                    ) >= :max_attempts
                    THEN CASE
                        WHEN COALESCE(account_lockout_count, 0) = 0
                        THEN :first_locked_until
                        ELSE :repeat_locked_until
                    END
                    ELSE NULL
                END,

            account_lockout_count =
                COALESCE(account_lockout_count, 0) + CASE
                    WHEN (
                        CASE
                            WHEN locked_until IS NOT NULL
                                 AND locked_until <= :now
                            THEN 1
                            ELSE COALESCE(failed_login_attempts, 0) + 1
                        END
                    ) >= :max_attempts
                    THEN 1
                    ELSE 0
                END

        WHERE id = :user_id
          AND is_active = 1
          AND status = 'Active'
          AND (
              locked_until IS NULL
              OR locked_until <= :now
          )

        RETURNING failed_login_attempts, locked_until
    """

_CLEAR_FAILURES = """
            UPDATE "system users auth"
            SET
                {password_hash}failed_login_attempts = 0,
                locked_until = NULL,
                account_lockout_count = 0
            WHERE id = :user_id""" + _ACTIVE_AND_UNLOCKED + """
            RETURNING id
        """


def _input_problem(username, password):
    """The refusal for input that cannot belong to an account, or None."""
    if not username or not password:
        return login_result("invalid", "Enter username and password.")

    if not validate_username(username):
        return refused("unknown_user", None, login_result("invalid", INVALID))

    # Keep compatibility with existing accounts.
    # Do not enforce the signup password minimum during login.
    if not isinstance(password, str) or len(password) > 64:
        return login_result("invalid", INVALID)

    return None


def _read_user(username):
    """The account, decrypted, or None. The connection is closed before Argon2 verification."""
    with autocommit_engine.connect() as conn:
        user = conn.execute(text(_SELECT_USER), {"username": username}).mappings().fetchone()
        return decrypt_user_row(user) if user else None


def _refused_after_change(user_id):
    """The update found the account locked or disabled by another request: say which."""
    with autocommit_engine.connect() as conn:
        current = conn.execute(
            text("""
                SELECT locked_until
                FROM "system users auth"
                WHERE id = :user_id
            """),
            {"user_id": user_id},
        ).mappings().fetchone()

    if current and current["locked_until"] and datetime.now() < current["locked_until"]:
        return refused("blocked", user_id, locked_result(current["locked_until"]))

    return refused("inactive", user_id, login_result("invalid", INVALID))


def _wrong_password(user):
    """Count the failed attempt atomically; lock the account at MAX_LOGIN_ATTEMPTS."""
    now = datetime.now()
    with autocommit_engine.connect() as conn:
        updated = conn.execute(
            text(_RECORD_FAILED_LOGIN),
            {
                "now": now,
                "first_locked_until": now + timedelta(minutes=FIRST_LOCKOUT_MINUTES),
                "repeat_locked_until": now + timedelta(minutes=REPEAT_LOCKOUT_MINUTES),
                "max_attempts": MAX_LOGIN_ATTEMPTS,
                "user_id": user["id"],
            },
        ).mappings().fetchone()

    if updated is None:
        return _refused_after_change(user["id"])

    if updated["locked_until"]:
        return refused("locked_now", user["id"], locked_result(updated["locked_until"]))

    attempts = int(updated["failed_login_attempts"] or 0)
    return refused("wrong_password", user["id"], login_result(
        "invalid",
        INVALID,
        attempts_left=MAX_LOGIN_ATTEMPTS - attempts,
    ))


def _clear_failures(user_id, new_hash):
    """Reset the failed attempts (and store an upgraded hash). False when the account changed meanwhile."""
    params = {"user_id": user_id, "now": datetime.now()}
    password_hash = ""
    if new_hash is not None:
        # A fixed SQL fragment; the hash itself is a bound parameter.
        password_hash = "password_hash = :password_hash, "
        params["password_hash"] = new_hash

    with autocommit_engine.connect() as conn:
        return conn.execute(text(_CLEAR_FAILURES.format(password_hash=password_hash)), params).fetchone() is not None


def authenticate_user(username, password):
    problem = _input_problem(username, password)
    if problem:
        return problem

    user = _read_user(username.strip())
    if user is None:
        return refused("unknown_user", None, login_result("invalid", INVALID))

    if user["is_active"] != 1 or user["status"] != "Active":
        return refused("inactive", user["id"], login_result("invalid", INVALID))

    locked_until = user["locked_until"]
    if locked_until and datetime.now() < locked_until:
        return refused("blocked", user["id"], locked_result(locked_until))

    # Argon2 runs outside any database connection.
    valid, needs_upgrade = verify_password(password, user["password_hash"])
    if not valid:
        return _wrong_password(user)

    new_hash = hash_password(password) if needs_upgrade else None
    if not _clear_failures(user["id"], new_hash):
        return _refused_after_change(user["id"])

    if user["mfa_status"] in ("RESET_REQUIRED", "PENDING_SETUP"):
        success_message = "Password accepted. New MFA setup is required."
    else:
        success_message = "Password accepted. Continue with TFA."

    return login_result(
        "success",
        success_message,
        user_id=user["id"],
        full_name=user["full_name"],
        username=user["username"],
        email=user["email"],
        role=user["role"],
        mfa_required=True,
        mfa_status=user["mfa_status"],
    )
