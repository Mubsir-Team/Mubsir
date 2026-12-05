"""Dash callbacks of User Investigation.

Two one-way callbacks, so no callback listens to a property it also writes:

    Risk Level  ->  Employee options/value          (update_employee_options)
    Employee + Analysis window  ->  the four cards  (update_investigation)

The earlier single callback read invest-user.value and also wrote
invest-user.options/value. Every response re-sent the options, the Dropdown
re-emitted its value, and the callback fired again: the cards kept rebuilding
without any user action. The cards are now rebuilt only when the employee or
the window actually differs from what is on screen (invest-rendered).
"""
from dash import Input, Output, State, html, no_update

from database.data_access import is_analyst
from pages.analyst.investigation.investigation_page import build_investigation, context_bar
from input_validation import validate_choice
from pages.analyst.investigation.investigation_service import (
    anchor_day,
    clean_anchor,
    get_investigation_validation_message,
)
from pages.analyst.investigation.risk_levels import RISK_LEVEL_FILTERS

_OK, _ERROR = "analyst-validation-message", "analyst-validation-message error"
_UNAUTHORIZED = "Unauthorized access. Analyst privileges are required."


def eligible_employees(risk_levels, risk_level):
    """Employees of the selected risk group, from the page-load snapshot."""
    risk_levels = risk_levels if isinstance(risk_levels, dict) else {}
    if not risk_level or risk_level == "All users":
        return list(risk_levels)
    return [employee for employee, level in risk_levels.items() if level == risk_level]


def register_investigation_callbacks(app):
    @app.callback(
        Output("invest-user", "options"),
        Output("invest-user", "value"),
        Input("invest-risk-level", "value"),
        State("invest-user", "value"),
        State("invest-risk-levels", "data"),
        prevent_initial_call=True,
    )
    def update_employee_options(risk_level, user, risk_levels):
        if not validate_choice(risk_level, RISK_LEVEL_FILTERS):
            # Not one of the listed options: keep the page as it is.
            return no_update, no_update
        # No database work here: the list comes from the page-load snapshot,
        # and the authorization check runs once, where data is read
        # (update_investigation).
        eligible = eligible_employees(risk_levels, risk_level)
        options = [{"label": employee, "value": employee} for employee in eligible]
        if user in eligible:
            # Same employee: do not touch the value, so the cards are not rebuilt.
            return options, no_update
        return options, (eligible[0] if eligible else None)

    @app.callback(
        Output("invest-content", "children"),
        Output("invest-validation-message", "children"),
        Output("invest-validation-message", "className"),
        Output("invest-bar", "children"),
        Output("invest-rendered", "data"),
        Input("invest-user", "value"),
        Input("time-range", "value"),
        State("invest-anchor", "data"),
        State("invest-rendered", "data"),
        prevent_initial_call=True,
    )
    def update_investigation(user, window, anchor, rendered):
        shown = {"user": user or "", "window": window}
        if rendered == shown:
            # The Dropdown/RadioItems re-sent the value already on screen.
            return no_update, no_update, no_update, no_update, no_update

        # One authorization check per request, before any data is read.
        if not is_analyst():
            return no_update, _UNAUTHORIZED, _ERROR, no_update, no_update

        # The anchor comes back from the browser: check it before it is used.
        anchor = clean_anchor(anchor)

        if not user:
            return (
                html.Div("No employees match this risk level.", className="empty"),
                "", _OK, context_bar(anchor, ""), shown,
            )

        message = get_investigation_validation_message(user, window)
        if message:
            return no_update, message, _ERROR, no_update, no_update

        return (
            build_investigation(user, window, anchor_day(anchor, user)),
            "", _OK, context_bar(anchor, user), shown,
        )
