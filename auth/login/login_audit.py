"""Audit records of refused sign-ins: one reason, one event."""

from pages.admin.audit_logs.audit_logs_service import safe_log_action


def log_refused_login(result, where="sign-in page"):
    """
    Record why authenticate_user() refused. Empty fields are not an attempt
    and are not recorded. The fifth wrong password is two events: the attempt,
    and the lock that followed it.
    """
    events = {
        "unknown_user": [("LOGIN_UNKNOWN_USER", "The username does not exist")],
        "inactive": [("LOGIN_INACTIVE_ACCOUNT", "The account is not active")],
        "wrong_password": [("LOGIN_PASSWORD_FAILED", "Wrong password")],
        "blocked": [("LOGIN_BLOCKED", "Refused because the account is locked")],
        "locked_now": [
            ("LOGIN_PASSWORD_FAILED", "Wrong password"),
            ("ACCOUNT_LOCKED", f"Locked for {result.get('minutes')} minutes after 5 failed sign-ins"),
        ],
    }
    for action, text in events.get(result.get("reason"), ()):
        safe_log_action(
            user_id=None,
            action=action,
            entity_id=result.get("account_id"),
            description=f"{text} ({where}).",
        )
