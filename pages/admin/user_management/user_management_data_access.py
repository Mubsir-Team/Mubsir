"""Database access of User Management."""

from sqlalchemy import text
from sqlalchemy.exc import IntegrityError

from database.data_access import engine
from input_validation import validate_database_id, validate_email, validate_full_name
from database.system_user_personal_data import decrypt_user_row, encrypt_personal_value, email_exists


def load_users(conditions, params, order):
    """conditions and order hold fixed SQL fragments only; every value is in params."""
    query = text(f"""
        SELECT
            id,
            username,
            full_name,
            email,
            role,
            status,
            is_active,
            mfa_status,
            created_at
        FROM "system users auth"
        WHERE {" AND ".join(conditions)}
        ORDER BY {order}, id
    """)

    with engine.connect() as conn:
        # Keep this layer focused on SQL; the service owns decryption.
        return [dict(row) for row in conn.execute(query, params).mappings().all()]


def load_requests(conditions, params):
    """conditions hold fixed SQL fragments only; every value is in params."""
    query = text(f"""
        SELECT
            id,
            first_name,
            middle_name,
            last_name,
            full_name,
            email,
            created_at
        FROM "system users auth"
        WHERE {" AND ".join(conditions)}
        ORDER BY created_at ASC NULLS LAST
    """)

    with engine.connect() as conn:
        # Return encrypted values; the service decrypts each row once.
        return [dict(row) for row in conn.execute(query, params).mappings().all()]


def approve_signup_request(user_id, audit):
    """
    Activate a pending request. True when it was approved.

    audit(conn, full_name, username) records the decision in the same
    transaction: without the record the request is not approved.
    """
    if not validate_database_id(user_id):
        return False

    user_id = int(user_id)

    try:
        return _approve_pending_request(user_id, audit)
    except IntegrityError:
        # The username is already in use. Nothing was saved.
        return False


def _approve_pending_request(user_id, audit):
    with engine.begin() as conn:
        user = conn.execute(
            text("""
                SELECT full_name, email, role, password_hash
                FROM "system users auth"
                WHERE id = :user_id
                  AND status = 'Pending'
                  AND is_active = 0
                FOR UPDATE
            """),
            {"user_id": user_id},
        ).mappings().one_or_none()

        if user is None:
            return False

        user = decrypt_user_row(user)

        # Registration only ever creates Security Analyst accounts; a request
        # with any other role or with invalid details is never activated.
        if (
            user["role"] != "Security Analyst"
            or not user["password_hash"]
            or not validate_full_name(user["full_name"])
            or not validate_email(user["email"])
        ):
            return False

        # Assign the login username to the approved account.
        username = f"AN-{user_id:04d}"

        result = conn.execute(
            text("""
                UPDATE "system users auth"
                SET username = :username,
                    status = 'Active',
                    is_active = 1,
                    mfa_status = 'PENDING_SETUP',
                    pending_mfa_secret = NULL
                WHERE id = :user_id
                  AND status = 'Pending'
                  AND is_active = 0
            """),
            {
                "username": username,
                "user_id": user_id,
            },
        )

        if result.rowcount != 1:
            return False

        audit(conn, user["full_name"], username)

    return True


def reject_signup_request(user_id, audit):
    """
    Reject a pending request. True when it was rejected.

    audit(conn, full_name) records the decision in the same transaction.
    """
    if not validate_database_id(user_id):
        return False

    user_id = int(user_id)

    with engine.begin() as conn:
        result = conn.execute(
            text("""
                UPDATE "system users auth"
                SET status = 'Rejected',
                    is_active = 0,
                    username = NULL,
                    mfa_status = 'PENDING_SETUP',
                    pending_mfa_secret = NULL
                WHERE id = :user_id
                  AND status = 'Pending'
                  AND is_active = 0
                RETURNING full_name
            """),
            {"user_id": user_id},
        ).one_or_none()

        if result is None:
            return False

        audit(conn, decrypt_user_row({"full_name": result.full_name})["full_name"])

    return True


def create_managed_user(full_name, username, email, password_hash):
    try:
        with engine.begin() as conn:
            if email_exists(conn, email):
                return {"status": "duplicate"}
            result = conn.execute(
                text("""
                    INSERT INTO "system users auth" (
                        username,
                        password_hash,
                        role,
                        is_active,
                        status,
                        full_name,
                        email,
                        mfa_status,
                        pending_mfa_secret
                    )
                    VALUES (
                        :username,
                        :password_hash,
                        'Security Analyst',
                        1,
                        'Active',
                        :full_name,
                        :email,
                        'PENDING_SETUP',
                        NULL
                    )
                    RETURNING id
                """),
                {
                    "username": username,
                    "password_hash": password_hash,
                    "full_name": encrypt_personal_value(full_name),
                    "email": encrypt_personal_value(email),
                },
            )

            user_id = result.scalar_one()

            return {
                "status": "success",
                "user_id": user_id,
                "username": username,
            }

    except IntegrityError as error:
        if getattr(
            getattr(error.orig, "diag", None),
            "constraint_name",
            None,
        ) in {
            "users_username_key",
            "users_username_lower_unique",
            "users_email_unique",
        }:
            return {"status": "duplicate"}

        raise


def reset_user_mfa(user_id):
    """
    Require a user to configure MFA again.
    Keeps the current secret until the new setup is confirmed.
    """

    with engine.begin() as conn:
        result = conn.execute(
            text("""
                UPDATE "system users auth"
                SET
                    mfa_status = 'RESET_REQUIRED',
                    pending_mfa_secret = NULL
                WHERE id = :user_id
                  AND is_active = 1
                  AND status = 'Active'
            """),
            {"user_id": user_id},
        )

    return result.rowcount == 1
