import logging

from dash import Input, Output, State, ctx, no_update

from database.data_access import is_admin
from pages.admin.audit_logs.audit_logs_page import audit_table_rows, records_summary
from pages.admin.audit_logs.audit_logs_service import (
    SEARCH_VALIDATION_MESSAGE,
    get_audit_logs_page,
    has_active_filters,
)


logger = logging.getLogger(__name__)

# Filter controls, in the order they appear in the callback signature.
FILTER_CONTROLS = (
    ("audit-search", "value"),
    ("audit-category-filter", "value"),
    ("audit-activity-filter", "value"),
    ("audit-outcome-filter", "value"),
    ("audit-user-filter", "value"),
    ("audit-date-range", "start_date"),
    ("audit-date-range", "end_date"),
)

NO_CONTROL_CHANGE = tuple(no_update for _ in FILTER_CONTROLS)
CLEARED_CONTROLS = tuple(None for _ in FILTER_CONTROLS)

MESSAGE_OK = "audit-message"
MESSAGE_ERROR = "audit-message error"

MAX_PAGE_DEPTH = 10_000


def _clean_stack(cursor_state):
    """Validate the client-side cursor stack: [None, id, id, ...]."""
    if not isinstance(cursor_state, dict):
        return [None]
    stack = cursor_state.get("stack")
    if not isinstance(stack, list) or not stack or len(stack) > MAX_PAGE_DEPTH:
        return [None]
    if stack[0] is not None:
        return [None]
    for item in stack[1:]:
        if isinstance(item, bool) or not isinstance(item, int) or item < 1:
            return [None]
    return stack


def _error_only(message, search_error=""):
    """Show an error without changing the table or applied filters."""
    return (
        no_update, message, MESSAGE_ERROR if message else MESSAGE_OK,
        # summary, older, newer, applied filters, cursor
        search_error, no_update, no_update, no_update, no_update, no_update,
        *NO_CONTROL_CHANGE,
    )


def register_audit_logs_callbacks(app):
    @app.callback(
        Output("audit-logs-table-body", "children"),
        Output("audit-logs-message", "children"),
        Output("audit-logs-message", "className"),
        Output("audit-search-error", "children"),
        Output("audit-logs-summary", "children"),
        Output("audit-older-btn", "disabled"),
        Output("audit-newer-btn", "disabled"),
        Output("audit-logs-applied-filters", "data"),
        Output("audit-logs-cursor", "data"),
        *[Output(component_id, prop) for component_id, prop in FILTER_CONTROLS],
        Input("audit-apply-filters", "n_clicks"),
        Input("audit-search", "n_submit"),
        Input("audit-clear-filters", "n_clicks"),
        Input("audit-refresh", "n_clicks"),
        Input("audit-older-btn", "n_clicks"),
        Input("audit-newer-btn", "n_clicks"),
        *[State(component_id, prop) for component_id, prop in FILTER_CONTROLS],
        State("audit-logs-applied-filters", "data"),
        State("audit-logs-cursor", "data"),
        # The first page is rendered by audit_logs_page(); do not query twice.
        prevent_initial_call=True,
    )
    def update_audit_logs(
        _apply_clicks,
        _search_submit,
        _clear_clicks,
        _refresh_clicks,
        _older_clicks,
        _newer_clicks,
        search,
        categories,
        activities,
        outcomes,
        user_ids,
        start_date,
        end_date,
        applied_filters,
        cursor_state,
    ):
        # Authorization is checked against the database on every data request.
        try:
            if not is_admin():
                return (
                    [], "Administrator access required.", MESSAGE_ERROR, "",
                    "", True, True, {}, {"stack": [None], "last_id": None, "has_more": False},
                    *NO_CONTROL_CHANGE,
                )
        except Exception:
            logger.exception("Audit Logs authorization check failed.")
            return _error_only("Unable to verify access. Please sign in again.")

        triggered = ctx.triggered_id
        # Both stores come back from the browser: anything that is not a dict
        # is treated as empty (the filters are validated again by the service).
        cursor_state = cursor_state if isinstance(cursor_state, dict) else {}
        filters = dict(applied_filters) if isinstance(applied_filters, dict) else {}
        stack = _clean_stack(cursor_state)
        control_outputs = NO_CONTROL_CHANGE

        if triggered in ("audit-apply-filters", "audit-search"):
            filters = {
                "search": search,
                "categories": categories or [],
                "activities": activities or [],
                "outcomes": outcomes or [],
                "user_ids": user_ids or [],
                "start_date": start_date,
                "end_date": end_date,
            }
            stack = [None]

        elif triggered == "audit-clear-filters":
            filters = {}
            stack = [None]
            control_outputs = CLEARED_CONTROLS

        elif triggered == "audit-refresh":
            # Keep the applied filters, jump back to the newest records.
            stack = [None]

        elif triggered == "audit-older-btn":
            last_id = (cursor_state or {}).get("last_id")
            if not (cursor_state or {}).get("has_more") or last_id is None:
                return _error_only("There are no older records.")
            stack = stack + [last_id]

        elif triggered == "audit-newer-btn":
            if len(stack) <= 1:
                return _error_only("You are already viewing the newest records.")
            stack = stack[:-1]

        else:
            return _error_only("Unsupported action.")

        try:
            result = get_audit_logs_page(filters=filters, before_id=stack[-1])
        except ValueError as exc:
            # Invalid search characters are shown beneath the search field.
            # Other filter errors remain in the page-level message area.
            error_text = str(exc)
            if error_text == SEARCH_VALIDATION_MESSAGE:
                return _error_only("", search_error=error_text)
            return _error_only(error_text)
        except Exception:
            logger.exception("Failed to retrieve Audit Logs.")
            return _error_only("Audit Logs could not be loaded. Please try again.")

        filtered = has_active_filters(filters)
        rows = result["rows"]
        empty_message = (
            "No audit records match the selected filters."
            if filtered
            else "No audit records found."
        )

        return (
            audit_table_rows(rows, empty_message),
            "",
            MESSAGE_OK,
            "",
            records_summary(len(rows), len(stack), filtered),
            not result["has_more"],
            len(stack) <= 1,
            filters,
            {
                "stack": stack,
                "last_id": result["last_id"],
                "has_more": result["has_more"],
            },
            *control_outputs,
        )