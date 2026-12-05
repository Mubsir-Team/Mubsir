"""Database access of the registration page."""

from sqlalchemy import text
from sqlalchemy.exc import IntegrityError

from database.data_access import engine
from database.system_user_personal_data import encrypt_personal_value, email_exists


def create_signup_request(
    full_name,
    email,
    password_hash,
    password_length,
    first_name,
    middle_name,
    last_name,
):
    # Enforce password length policy
    if (
        not isinstance(password_length, int)
        or not 12 <= password_length <= 64
    ):
        return {"status": "invalid_password"}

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
                        first_name,
                        middle_name,
                        last_name,
                        email,
                        mfa_status
                    )
                    VALUES (
                        NULL,
                        :password_hash,
                        'Security Analyst',
                        0,
                        'Pending',
                        :full_name,
                        :first_name,
                        :middle_name,
                        :last_name,
                        :email,
                        'PENDING_SETUP'
                    )
                    RETURNING id
                """),
                {
                    "password_hash": password_hash,
                    "full_name": encrypt_personal_value(full_name),
                    "first_name": encrypt_personal_value(first_name),
                    "middle_name": encrypt_personal_value(middle_name),
                    "last_name": encrypt_personal_value(last_name),
                    "email": encrypt_personal_value(email),
                },
            )

            user_id = result.scalar_one()

            return {
                "status": "success",
                "user_id": user_id,
            }

    except IntegrityError as error:
        constraint_name = getattr(
            getattr(error.orig, "diag", None),
            "constraint_name",
            None,
        )

        if constraint_name == "users_email_unique":
            return {"status": "duplicate"}

        raise
