
import logging
from pathlib import Path
from input_validation import validate_otp, validate_user_id

import pyotp
from cryptography.fernet import Fernet
from sqlalchemy import text

from database.data_access import autocommit_engine, engine

logger = logging.getLogger(__name__)


# ==================================================
# CONFIGURATION
# ==================================================

ROOT = Path(__file__).resolve().parents[2]
KEY_PATH = ROOT / ".encryption_key"

MFA_ISSUER = "MUBSIR"
MFA_STATUSES = (
    "DISABLED",
    "PENDING_SETUP",
    "ENABLED",
    "RESET_REQUIRED",
)


def _valid_user_id(user_id):
    """Validate a database user identifier before using it."""
    if isinstance(user_id, bool) or not isinstance(user_id, (str, int)):
        return False
    return validate_user_id(str(user_id))


def _mfa_result(status, message):
    """Return a consistent MFA service result."""
    return {
        "status": status,
        "message": message,
    }


# ==================================================
# ENCRYPTION
# ==================================================

def _get_encryption_key():
    """Load the MFA encryption key."""

    if not KEY_PATH.exists():
        raise FileNotFoundError(
            "MFA encryption key was not found."
        )

    return KEY_PATH.read_bytes()


def encrypt_mfa_secret(secret):
    """Encrypt a TOTP secret before database storage."""

    if not secret:
        raise ValueError("Secret cannot be empty.")

    return Fernet(
        _get_encryption_key()
    ).encrypt(
        secret.encode("utf-8")
    ).decode("utf-8")


def decrypt_mfa_secret(encrypted_secret):
    """Decrypt a stored TOTP secret."""

    if not encrypted_secret:
        return None

    return Fernet(
        _get_encryption_key()
    ).decrypt(
        encrypted_secret.encode("utf-8")
    ).decode("utf-8")


# ==================================================
# MFA SECRET GENERATION
# ==================================================

def generate_mfa_secret():
    """Generate a new random TOTP secret."""

    return pyotp.random_base32()


def get_mfa_setup_data(username, secret):
    """Generate provisioning URI for authenticator apps."""

    return pyotp.TOTP(secret).provisioning_uri(
        name=username,
        issuer_name=MFA_ISSUER,
    )


# ==================================================
# GET MFA STATUS
# ==================================================

def get_mfa_status(user_id):
    """Return the current MFA status of an active user."""

    if not _valid_user_id(user_id):
        return None

    with engine.connect() as conn:

        return conn.execute(
            text("""
                SELECT mfa_status
                FROM "system users auth"
                WHERE id = :user_id
                  AND is_active = 1
                  AND status = 'Active'
            """),
            {"user_id": user_id},
        ).scalar_one_or_none()


# ==================================================
# BEGIN MFA SETUP
# ==================================================


def begin_mfa_setup(user_id):
    """
    Initialize MFA setup for new users and existing users
    who want to reconfigure MFA.
    """

    if not _valid_user_id(user_id):
        return None

    with engine.begin() as conn:

        user = conn.execute(
            text("""
                SELECT
                    username,
                    mfa_status,
                    pending_mfa_secret
                FROM "system users auth"
                WHERE id = :user_id
                  AND is_active = 1
                  AND status = 'Active'
                FOR UPDATE
            """),
            {"user_id": user_id},
        ).mappings().one_or_none()

        if not user:
            return None

        status = user["mfa_status"]

        if status not in (
            "DISABLED",
            "RESET_REQUIRED",
            "PENDING_SETUP",
            "ENABLED",
        ):
            return None

        # Existing enabled user:
        # Generate a new secret but keep the old MFA active.
        if status == "ENABLED":

            secret = generate_mfa_secret()

            encrypted_secret = encrypt_mfa_secret(secret)

            conn.execute(
                text("""
                    UPDATE "system users auth"
                    SET pending_mfa_secret = :secret
                    WHERE id = :user_id
                """),
                {
                    "secret": encrypted_secret,
                    "user_id": user_id,
                },
            )

        else:

            # Reuse an existing pending secret if available.
            if user["pending_mfa_secret"]:

                try:
                    secret = decrypt_mfa_secret(
                        user["pending_mfa_secret"]
                    )

                except Exception:
                    logger.exception("Stored pending MFA secret could not be decrypted")
                    return None

            else:

                secret = generate_mfa_secret()

                encrypted_secret = encrypt_mfa_secret(secret)

                conn.execute(
                    text("""
                        UPDATE "system users auth"
                        SET pending_mfa_secret = :secret
                        WHERE id = :user_id
                    """),
                    {
                        "secret": encrypted_secret,
                        "user_id": user_id,
                    },
                )

            # New users and users requiring a reset
            # move to PENDING_SETUP.
            conn.execute(
                text("""
                    UPDATE "system users auth"
                    SET mfa_status = 'PENDING_SETUP'
                    WHERE id = :user_id
                """),
                {"user_id": user_id},
            )

        return get_mfa_setup_data(
            user["username"],
            secret,
        )



# ==================================================
# GET PENDING MFA SETUP DATA
# ==================================================

def get_pending_mfa_setup_data(user_id):
    """
    Retrieve pending secret and provisioning URI.
    Use only after the user has authenticated.
    """

    if not _valid_user_id(user_id):
        return None

    with engine.connect() as conn:

        user = conn.execute(
            text("""
                SELECT
                    username,
                    pending_mfa_secret
                FROM "system users auth"
                WHERE id = :user_id
                  AND is_active = 1
                  AND status = 'Active'
                  AND mfa_status IN (
                      'PENDING_SETUP',
                      'ENABLED'
                  )
            """),
            {"user_id": user_id},
        ).mappings().one_or_none()

    if not user or not user["pending_mfa_secret"]:
        return None

    try:
        secret = decrypt_mfa_secret(
            user["pending_mfa_secret"]
        )

        return {
            "secret": secret,
            "provisioning_uri": get_mfa_setup_data(
                user["username"],
                secret,
            ),
        }

    except Exception:
        logger.exception("MFA setup data could not be prepared")
        return None


# ==================================================
# CONFIRM MFA SETUP
# ==================================================

def confirm_mfa_setup(user_id, code):
    """
    Verify the new TOTP code and activate/reconfigure MFA.
    Returns a consistent status/message result.
    """

    if not _valid_user_id(user_id):
        return _mfa_result("invalid", "Unable to verify the MFA setup.")

    if not validate_otp(code):
        return _mfa_result(
            "invalid",
            "Enter a valid 6-digit authentication code.",
        )

    with engine.begin() as conn:
        user = conn.execute(
            text("""
                SELECT pending_mfa_secret
                FROM "system users auth"
                WHERE id = :user_id
                  AND is_active = 1
                  AND status = 'Active'
                  AND mfa_status IN (
                      'PENDING_SETUP',
                      'ENABLED'
                  )
                FOR UPDATE
            """),
            {"user_id": user_id},
        ).mappings().one_or_none()

        if not user or not user["pending_mfa_secret"]:
            return _mfa_result(
                "invalid",
                "MFA setup is unavailable. Please restart the setup process.",
            )

        try:
            secret = decrypt_mfa_secret(user["pending_mfa_secret"])
            valid = bool(
                secret
                and pyotp.TOTP(secret).verify(code, valid_window=1)
            )
        except Exception:
            logger.exception("MFA setup code could not be verified")
            return _mfa_result(
                "error",
                "Unable to verify the authentication code. Please try again.",
            )

        if not valid:
            return _mfa_result(
                "invalid",
                "Invalid or expired authentication code. Please try again.",
            )

        result = conn.execute(
            text("""
                UPDATE "system users auth"
                SET
                    mfa_secret = pending_mfa_secret,
                    pending_mfa_secret = NULL,
                    mfa_status = 'ENABLED'
                WHERE id = :user_id
                  AND mfa_status IN (
                      'PENDING_SETUP',
                      'ENABLED'
                  )
            """),
            {"user_id": user_id},
        )

        if result.rowcount != 1:
            return _mfa_result(
                "error",
                "MFA could not be activated. Please try again.",
            )

        return _mfa_result(
            "success",
            "MFA activated successfully.",
        )


# ==================================================
# VERIFY MFA DURING LOGIN
# ==================================================

def verify_user_totp(user_id, code):
    """
    Verify TOTP during normal login.

    Only enabled accounts can pass this function.
    Returns a consistent status/message result.
    """

    if not _valid_user_id(user_id):
        return _mfa_result("invalid", "Invalid or expired authentication code.")

    if not validate_otp(code):
        return _mfa_result(
            "invalid",
            "Enter a valid 6-digit authentication code.",
        )

    with autocommit_engine.connect() as conn:
        encrypted_secret = conn.execute(
            text("""
                SELECT mfa_secret
                FROM "system users auth"
                WHERE id = :user_id
                  AND is_active = 1
                  AND status = 'Active'
                  AND mfa_status = 'ENABLED'
            """),
            {"user_id": user_id},
        ).scalar_one_or_none()

    if not encrypted_secret:
        return _mfa_result(
            "invalid",
            "Invalid or expired authentication code.",
        )

    try:
        secret = decrypt_mfa_secret(encrypted_secret)
        valid = bool(
            secret
            and pyotp.TOTP(secret).verify(code, valid_window=1)
        )
    except Exception:
        logger.exception("MFA sign-in code could not be verified")
        return _mfa_result(
            "error",
            "Unable to verify the authentication code. Please try again.",
        )

    if not valid:
        return _mfa_result(
            "invalid",
            "Invalid or expired authentication code.",
        )

    return _mfa_result("success", "MFA verification successful.")
