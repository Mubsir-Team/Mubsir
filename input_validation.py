
import re
import unicodedata
from datetime import date, datetime


# --------------------------------------------------
# USERNAME VALIDATION
# --------------------------------------------------

def validate_username(value):
    if not isinstance(value, str):
        return False

    value = value.strip()

    if not value or len(value) > 25:
        return False

    return bool(
        re.fullmatch(r"[a-zA-Z0-9_.-]+", value)
    )


# --------------------------------------------------
# NAME VALIDATION
# --------------------------------------------------

def validate_name(value, required=True):
    if not isinstance(value, str):
        return False

    value = value.strip()

    if not value:
        return not required

    if len(value) > 25:
        return False

    if any(
        unicodedata.category(char).startswith("C")
        for char in value
    ):
        return False

    return bool(
        re.fullmatch(
             r"[^\W\d_]+(?:[ '-][^\W\d_]+)*",
            value,
            flags=re.UNICODE
        )
    )


# --------------------------------------------------
# FULL NAME VALIDATION
# --------------------------------------------------

MAX_FULL_NAME_LENGTH = 100


def validate_full_name(value):
    """
    Validate a complete name of one or more words separated by spaces.
    Each word follows validate_name(); the total length may exceed the
    limit that validate_name() applies to a single name.
    """
    if not isinstance(value, str):
        return False

    value = value.strip()

    if not value or len(value) > MAX_FULL_NAME_LENGTH:
        return False

    return all(validate_name(word) for word in re.split(r" +", value))


# --------------------------------------------------
# EMAIL VALIDATION
# --------------------------------------------------

def validate_email(value):
    if not isinstance(value, str):
        return False

    value = value.strip()

    if not value or len(value) > 254:
        return False

    if value.count("@") != 1:
        return False

    local, domain = value.rsplit("@", 1)

    if not local or len(local) > 64:
        return False

    if not domain or "." not in domain:
        return False

    local_pattern = (
        r"[A-Za-z0-9!#$%&'*+/=?^_`{|}~-]+"
        r"(?:\.[A-Za-z0-9!#$%&'*+/=?^_`{|}~-]+)*"
    )

    domain_pattern = (
        r"[A-Za-z0-9]"
        r"(?:[A-Za-z0-9-]*[A-Za-z0-9])?"
        r"(?:\.[A-Za-z0-9]"
        r"(?:[A-Za-z0-9-]*[A-Za-z0-9])?)+"
    )

    return bool(
        re.fullmatch(local_pattern, local)
        and re.fullmatch(domain_pattern, domain)
    )


# --------------------------------------------------
# PASSWORD VALIDATION
# --------------------------------------------------

def validate_password(value):
    if not isinstance(value, str):
        return False

    return 12 <= len(value) <= 64


# --------------------------------------------------
# MFA / OTP VALIDATION
# --------------------------------------------------

def validate_otp(value):
    if not isinstance(value, str):
        return False

    return bool(
        re.fullmatch(r"[0-9]{6}", value)
    )


# --------------------------------------------------
# SEARCH INPUT VALIDATION
# --------------------------------------------------

def validate_search(value, max_length=50, allow_names=False):
    """
    Validate optional free-text search input.

    allow_names also accepts what stored names and emails can contain:
    letters of any language, apostrophes and the plus sign.
    """
    if value is None:
        return True

    if not isinstance(value, str):
        return False

    value = value.strip()

    if len(value) > max_length:
        return False

    if allow_names:
        return all(
            char in " _.@-+'\u2019"
            or unicodedata.category(char)[0] in ("L", "M")
            or unicodedata.category(char) == "Nd"
            for char in value
        )

    return bool(re.fullmatch(r"[a-zA-Z0-9_.@\- ]*", value))


# --------------------------------------------------
# USER ID VALIDATION
# --------------------------------------------------

def validate_user_id(value):
    if not isinstance(value, str):
        return False

    return bool(
        re.fullmatch(r"[A-Za-z0-9_-]{1,50}", value)
    )


# --------------------------------------------------
# ALERT ID VALIDATION
# --------------------------------------------------

def validate_alert_id(value):
    if not isinstance(value, str):
        return False

    return bool(
        re.fullmatch(r"[A-Za-z0-9_-]{1,50}", value)
    )


# --------------------------------------------------
# ANALYST NOTE VALIDATION
# --------------------------------------------------

MAX_ANALYST_NOTE_LENGTH = 500


def validate_analyst_note(value):
    if value is None:
        return True

    if not isinstance(value, str):
        return False

    if len(value) > MAX_ANALYST_NOTE_LENGTH:
        return False

    allowed_pattern = (
        r"""[a-zA-Z0-9 \t\n!"#$%&'()*+,\-./:;=?@\[\]^_`{|}~]*"""
    )

    return bool(re.fullmatch(allowed_pattern, value))



# --------------------------------------------------
# INTEGER / DATABASE ID VALIDATION
# --------------------------------------------------

def validate_integer(value, minimum=0, maximum=None):
    """
    Validate an integer value, including numeric strings received
    from Dash components. Boolean values are not accepted as integers.
    """
    if isinstance(value, bool):
        return False

    if isinstance(value, int):
        number = value
    elif isinstance(value, str) and re.fullmatch(r"[0-9]+", value):
        number = int(value)
    else:
        return False

    if not isinstance(minimum, int) or isinstance(minimum, bool):
        return False

    if maximum is not None and (
        not isinstance(maximum, int) or isinstance(maximum, bool)
    ):
        return False

    if number < minimum:
        return False

    if maximum is not None and number > maximum:
        return False

    return True


def validate_database_id(value):
    """Validate a positive numeric database identifier."""
    return validate_integer(value, minimum=1)


# --------------------------------------------------
# DATE VALIDATION
# --------------------------------------------------

def validate_date(value):
    """Accept a date object or a strict YYYY-MM-DD date string."""
    if isinstance(value, datetime):
        return False

    if isinstance(value, date):
        return True

    if not isinstance(value, str):
        return False

    if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", value):
        return False

    try:
        date.fromisoformat(value)
        return True
    except ValueError:
        return False


def validate_date_range(start_date=None, end_date=None):
    """Validate optional ISO dates and ensure the start is not after the end."""
    if start_date in (None, ""):
        start_date = None

    if end_date in (None, ""):
        end_date = None

    if start_date is not None and not validate_date(start_date):
        return False

    if end_date is not None and not validate_date(end_date):
        return False

    if start_date is not None and end_date is not None:
        start_value = (
            start_date if isinstance(start_date, date)
            else date.fromisoformat(start_date)
        )
        end_value = (
            end_date if isinstance(end_date, date)
            else date.fromisoformat(end_date)
        )

        if start_value > end_value:
            return False

    return True


# --------------------------------------------------
# ALLOWLIST VALIDATION
# --------------------------------------------------

def validate_choice(value, allowed_values):
    return (
        isinstance(value, str)
        and value in allowed_values
    )
