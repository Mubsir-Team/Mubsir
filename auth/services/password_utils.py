
import bcrypt
import string

from argon2 import PasswordHasher, Type
from argon2.exceptions import (
    VerifyMismatchError,
    VerificationError,
    InvalidHashError,
)


# --------------------------------------------------
# ARGON2ID PASSWORD HASHING CONFIGURATION
# --------------------------------------------------

password_hasher = PasswordHasher(
    time_cost=3,
    memory_cost=65536,
    parallelism=4,
    hash_len=32,
    salt_len=16,
    type=Type.ID,
)


# --------------------------------------------------
# PASSWORD HASHING
# --------------------------------------------------

def hash_password(password):
    """Hash a password using Argon2id."""
    if not isinstance(password, str):
        raise ValueError("Password must be a string.")
    return password_hasher.hash(password)


# --------------------------------------------------
# PASSWORD VERIFICATION
# --------------------------------------------------

def verify_password(password, stored_hash):
    """
    Verify a password against its stored hash.

    Supports:
    - Argon2id
    - Legacy bcrypt hashes

    Returns:
        (valid, needs_upgrade)
    """

    if not password or not stored_hash:
        return False, False

    # Verify Argon2id hash
    if stored_hash.startswith("$argon2id$"):
        try:
            valid = password_hasher.verify(
                stored_hash,
                password,
            )

            return (
                valid,
                password_hasher.check_needs_rehash(
                    stored_hash
                ),
            )

        except (
            VerifyMismatchError,
            VerificationError,
            InvalidHashError,
        ):
            return False, False

    # Verify legacy bcrypt hash
    if stored_hash.startswith(("$2a$", "$2b$", "$2y$")):
        try:
            valid = bcrypt.checkpw(
                password.encode("utf-8"),
                stored_hash.encode("utf-8"),
            )

            return valid, valid

        except (ValueError, TypeError):
            return False, False

    return False, False


# --------------------------------------------------
# PASSWORD REQUIREMENTS
# --------------------------------------------------

MIN_PASSWORD_LENGTH = 12


def get_password_checks(password):
    """
    Check password requirements using simple rules.
    """
    if not isinstance(password, str):
        password = ""
    

    return {
        "length": len(password) >= MIN_PASSWORD_LENGTH,

        "uppercase": any(
            char.isupper() for char in password
        ),

        "lowercase": any(
            char.islower() for char in password
        ),

        "number": any(
            char.isdigit() for char in password
        ),

        "special": any(
            char in string.punctuation
            for char in password
        ),
    }


# --------------------------------------------------
# PASSWORD STRENGTH EVALUATION
# --------------------------------------------------

def evaluate_password_strength(
    password,
    first_name=None,
    middle_name=None,
    last_name=None,
    email=None,
):
    """
    Evaluate password strength using rule-based scoring.

    Score:
        0-1: Weak
        2: Fair
        3-4: Good
        5: Strong
    """

    checks = get_password_checks(password)

    score = sum(checks.values())

    if score <= 1:
        strength = "Weak"

    elif score == 2:
        strength = "Fair"

    elif score <= 4:
        strength = "Good"

    else:
        strength = "Strong"

    feedback = []

    if not checks["length"]:
        feedback.append(
            "Use at least 12 characters."
        )

    if not checks["uppercase"]:
        feedback.append(
            "Add an uppercase letter."
        )

    if not checks["lowercase"]:
        feedback.append(
            "Add a lowercase letter."
        )

    if not checks["number"]:
        feedback.append(
            "Add a number."
        )

    if not checks["special"]:
        feedback.append(
            "Add a special character."
        )

    return {
        "score": score,
        "strength": strength,
        "checks": checks,
        "feedback": feedback,
    }


# --------------------------------------------------
# PASSWORD REQUIREMENTS VALIDATION
# --------------------------------------------------

def validate_password_requirements(password):
    """
    Validate all mandatory password requirements.

    Returns:
        None if valid.
        Error message if invalid.
    """

    checks = get_password_checks(password)

    if not checks["length"]:
        return "Password must contain at least 12 characters."

    if not checks["uppercase"]:
        return "Password must contain at least one uppercase letter."

    if not checks["lowercase"]:
        return "Password must contain at least one lowercase letter."

    if not checks["number"]:
        return "Password must contain at least one number."

    if not checks["special"]:
        return "Password must contain at least one special character."

    return None
