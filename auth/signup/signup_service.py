

from auth.services.password_utils import (
    hash_password,
    evaluate_password_strength,
    validate_password_requirements,
)

from input_validation import (
    validate_name,
    validate_email,
    validate_password,
)

from auth.signup.signup_data_access import create_signup_request
from pages.admin.audit_logs.audit_logs_service import safe_log_action


PASSWORD_LENGTH_MESSAGE = "Password must contain between 12 and 64 characters."
MISMATCH_MESSAGE = "Passwords do not match."
INVALID_EMAIL_MESSAGE = "Please enter a valid email address."

# The message for a field of the wrong type (checked before any string operation).
_TYPE_MESSAGES = (
    ("first_name", str, "Invalid first name."),
    ("last_name", str, "Invalid last name."),
    ("middle_name", (str, type(None)), "Invalid middle name."),
    ("email", str, INVALID_EMAIL_MESSAGE),
    ("password", str, "Invalid password."),
    ("confirm_password", str, MISMATCH_MESSAGE),
)


def _type_problem(fields):
    if not all(fields[name] for name in ("first_name", "last_name", "email", "password", "confirm_password")):
        return "Please complete all required fields."
    for name, kind, message in _TYPE_MESSAGES:
        if not isinstance(fields[name], kind):
            return message
    return None


def _name_or_email_problem(first_name, middle_name, last_name, email):
    if not validate_name(first_name):
        return "Please enter a valid first name."
    if middle_name and not validate_name(middle_name, required=False):
        return "Please enter a valid middle name."
    if not validate_name(last_name):
        return "Please enter a valid last name."
    if not validate_email(email):
        return INVALID_EMAIL_MESSAGE
    return None


def _password_problem(password, confirm_password, first_name, middle_name, last_name, email):
    if not validate_password(password):
        return PASSWORD_LENGTH_MESSAGE
    if len(confirm_password) > 64:
        return MISMATCH_MESSAGE

    requirements_error = validate_password_requirements(password)
    if requirements_error:
        return requirements_error

    strength = evaluate_password_strength(password, first_name, middle_name, last_name, email)
    if strength["score"] < 3:
        return "Password is too weak. Please choose a stronger password."

    if password != confirm_password:
        return MISMATCH_MESSAGE
    return None


_CREATE_FAILURES = {
    "invalid_password": PASSWORD_LENGTH_MESSAGE,
    "duplicate": "This email is already registered.",
}


def register_user(
    first_name,
    middle_name,
    last_name,
    email,
    password,
    confirm_password,
):
    """Validate a sign-up and store it as a request waiting for approval. Returns the message to show."""
    problem = _type_problem({
        "first_name": first_name,
        "middle_name": middle_name,
        "last_name": last_name,
        "email": email,
        "password": password,
        "confirm_password": confirm_password,
    })
    if problem:
        return problem

    first_name = first_name.strip()
    middle_name = (middle_name or "").strip()
    last_name = last_name.strip()
    email = email.strip().lower()

    problem = (
        _name_or_email_problem(first_name, middle_name, last_name, email)
        or _password_problem(password, confirm_password, first_name, middle_name, last_name, email)
    )
    if problem:
        return problem

    # The password is hashed before it reaches the database.
    result = create_signup_request(
        full_name=" ".join(part for part in [first_name, middle_name, last_name] if part),
        email=email,
        password_hash=hash_password(password),
        password_length=len(password),
        first_name=first_name,
        middle_name=middle_name or None,
        last_name=last_name,
    )

    if result["status"] != "success":
        return _CREATE_FAILURES.get(result["status"], "Unable to submit your registration request.")

    safe_log_action(
        user_id=None,
        action="SIGNUP",
        entity_id=result.get("user_id"),
        description="A new registration request was submitted.",
    )

    return (
        "Registration submitted successfully! "
        "Your request is waiting for administrator approval. "
        "Your Analyst ID will be assigned after approval."
    )
