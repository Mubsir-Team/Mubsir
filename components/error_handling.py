
import logging

from dash import set_props
from flask import session

from sqlalchemy.exc import (
    OperationalError,
    InterfaceError,
    DisconnectionError,
    DBAPIError,
)

logger = logging.getLogger("mubsir.errors")


def is_database_error(error):
    current = error
    visited = set()

    while current is not None and id(current) not in visited:
        visited.add(id(current))

        if isinstance(
            current,
            (
                OperationalError,
                InterfaceError,
                DisconnectionError,
            ),
        ):
            return True

        if (
            isinstance(current, DBAPIError)
            and current.connection_invalidated
        ):
            return True

        current = (
            getattr(current, "orig", None)
            or getattr(current, "__cause__", None)
            or getattr(current, "__context__", None)
        )

    return False


def global_callback_error_handler(error):

    database_failure = is_database_error(error)
    if database_failure:
        # Let the periodic health monitor know that the user has already
        # received the outage notification; it will notify again on recovery.
        try:
            session["database_health_status"] = "disconnected"
        except RuntimeError:
            pass
        # Start the connection monitor (app.py): it is off while the database works.
        try:
            set_props("database-health-interval", {"disabled": False})
        except Exception:
            logger.exception("Failed to start the database connection monitor.")

        title = "Database Connection Issue"

        message = (
            "We are temporarily unable to connect to the database. "
            "Some system features may not be available. "
            "Please try again shortly."
        )

        logger.error(
            "Database connection failure in Dash callback.",
            exc_info=(type(error), error, error.__traceback__),
        )

    else:
        title = "System Error"

        message = (
            "Something went wrong while processing your request. "
            "Please try again. If the problem continues, "
            "contact the system administrator."
        )

        logger.error(
            "Unhandled Dash callback exception.",
            exc_info=(type(error), error, error.__traceback__),
        )

    try:
        set_props(
            "global-error-title",
            {"children": title},
        )

        set_props(
            "global-error-message",
            {"children": message},
        )

        set_props(
            "global-error-banner",
            {
                "hidden": False,
                "className": (
                    "global-error-banner database-error-toast"
                    if database_failure
                    else "global-error-banner"
                ),
            },
        )

    except Exception:
        logger.exception(
            "Failed to display global error notification."
        )

    return None
