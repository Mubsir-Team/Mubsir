from auth.login.login_service import authenticate_user
from input_validation import validate_username, validate_user_id

from auth.tfa.tfa_service import (
    begin_mfa_setup,
    get_pending_mfa_setup_data,
    confirm_mfa_setup,
)


def verify_mfa_setup_credentials(
    username,
    password,
    expected_user_id,
):
    """
    Verify credentials and ensure that the account
    matches the account currently signing in.
    """

    if not isinstance(username, str) or not username.strip():
        return {
            "status": "invalid",
            "message": "Enter your username and password.",
        }

    if not isinstance(password, str) or not password:
        return {
            "status": "invalid",
            "message": "Enter your username and password.",
        }

    if not validate_username(username):
        return {
            "status": "invalid",
            "message": "Invalid username or password.",
        }

    if (
        isinstance(expected_user_id, bool)
        or not isinstance(expected_user_id, (str, int))
        or not validate_user_id(str(expected_user_id))
    ):
        return {
            "status": "invalid",
            "message": "Unable to verify the current login session.",
        }

    result = authenticate_user(username, password)

    if result["status"] != "success":
        return {
            "status": result["status"],
            "message": (
                result.get("message", "Account temporarily locked.")
                if result["status"] == "locked"
                else "Invalid username or password."
            ),
            "refused": result,
        }

    if str(result["user_id"]) != str(expected_user_id):
        return {
            "status": "invalid",
            "message": "Credentials do not match the current login account.",
        }

    if result.get("mfa_status") not in (
        "DISABLED",
        "RESET_REQUIRED",
        "PENDING_SETUP",
        "ENABLED",
    ):
        return {
            "status": "invalid",
            "message": "MFA setup is not available.",
        }

    provisioning_uri = begin_mfa_setup(expected_user_id)

    if not provisioning_uri:
        return {
            "status": "error",
            "message": "Unable to initialize MFA setup. Please try again.",
        }

    setup_data = get_pending_mfa_setup_data(expected_user_id)

    if not setup_data:
        return {
            "status": "error",
            "message": "Unable to retrieve MFA setup data. Please try again.",
        }

    return {
        "status": "success",
        "message": "Credentials verified. Scan the QR code to continue.",
        "secret": setup_data["secret"],
        "provisioning_uri": setup_data["provisioning_uri"],
    }


def activate_mfa_setup(user_id, code):
    """
    Verify the first OTP and activate MFA.
    Returns the MFA service status/message result.
    """
    return confirm_mfa_setup(user_id, code)
