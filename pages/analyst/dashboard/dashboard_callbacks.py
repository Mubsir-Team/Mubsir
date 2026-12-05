"""Dash callbacks of the Dashboard.

Two separate callbacks on purpose: the dates and Run Today refresh the same content independently."""

import pandas as pd
from dash import Input, Output, State, no_update

from database.data_access import is_analyst
from pages.analyst.dashboard.dashboard_page import build_dashboard_content
from pages.analyst.dashboard.dashboard_service import get_dashboard_validation_message


def _run_day(phase):
    """The day Run Today has just analysed, or None."""
    phase = phase if isinstance(phase, dict) else {}
    day = pd.to_datetime(phase.get("date"), errors="coerce") if phase.get("phase") == "done" else None
    return None if day is None or pd.isna(day) else day


def _rebuild(start_date, end_date, phase):
    if not is_analyst():
        return no_update, "Unauthorized access. Analyst privileges are required."
    message = get_dashboard_validation_message(start_date, end_date)
    if message or not start_date or not end_date:
        return no_update, message or "Select both dates."
    return build_dashboard_content(start_date, end_date, _run_day(phase)), ""


def register_dashboard_callbacks(app):
    @app.callback(
        Output("dashboard-content", "children"),
        Output("dashboard-validation-message", "children"),
        Input("dashboard-start-date", "date"),
        Input("dashboard-end-date", "date"),
        State("mubsir-run-phase", "data"),
    )
    def refresh_on_dates(start_date, end_date, phase):
        return _rebuild(start_date, end_date, phase)

    @app.callback(
        Output("dashboard-content", "children", allow_duplicate=True),
        Output("dashboard-validation-message", "children", allow_duplicate=True),
        Input("mubsir-run-phase", "data"),
        State("dashboard-start-date", "date"),
        State("dashboard-end-date", "date"),
        prevent_initial_call=True,
    )
    def refresh_on_run_today(phase, start_date, end_date):
        if (phase or {}).get("phase") not in ("waiting", "done", "error", "cleared"):
            return no_update, no_update   # refresh only when the stored results actually changed
        return _rebuild(start_date, end_date, phase)
