"""Dash callbacks for the Analyst Alerts list."""

from dash import Input, Output, State, ctx, no_update

from database.data_access import is_analyst
from pages.analyst.alerts.list.page import alert_table
from pages.analyst.alerts.list.service import get_alert_filter_validation_message, get_alerts

_OK, _ERROR = "analyst-validation-message", "analyst-validation-message error"


def register_alert_list_callbacks(app):
    @app.callback(
        Output("alert-list", "children"),
        Output("alerts-page", "data"),
        Output("alert-filter-message", "children"),
        Output("alert-filter-message", "className"),
        Input("status-filter", "value"),
        Input("user-search", "value"),
        Input("priority-filter", "value"),
        Input("alerts-prev", "n_clicks"),
        Input("alerts-next", "n_clicks"),
        State("alerts-page", "data"),
        prevent_initial_call=True,
    )
    def update_alerts(status, search, priority, _prev, _next, page):
        if not is_analyst():
            return [], no_update, "Unauthorized access. Analyst privileges are required.", _ERROR

        status, search, priority = status or "All", search or "", priority or "All"
        message = get_alert_filter_validation_message(status, search, priority)
        if message:
            return no_update, no_update, message, _ERROR

        page = page if isinstance(page, int) and page > 0 else 1
        page = {"alerts-prev": max(1, page - 1), "alerts-next": page + 1}.get(ctx.triggered_id, 1)
        result = get_alerts(status, search, priority, page)
        return alert_table(result), result["page"], "", _OK
