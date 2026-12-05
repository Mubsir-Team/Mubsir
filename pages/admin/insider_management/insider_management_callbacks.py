from dash import Input, Output, Patch, State, ctx, no_update, set_props
from dash.exceptions import PreventUpdate

from input_validation import validate_integer
from pages.admin.insider_management.insider_management_page import (
    ACTION_COLUMN,
    insider_record,
    insider_table,
    records_summary,
)
from pages.admin.insider_management.insider_management_service import (
    FILTER_FIELDS,
    FORM_FIELDS,
    InsiderAccessDenied,
    InsiderValidationError,
    add_insider,
    apply_filters,
    change_status,
    error_message,
    get_current_view,
    get_initial_insiders,
    prepare_status_change,
    require_admin,
)


MODAL_CLOSED = "mubsir-modal-overlay"
MODAL_OPEN = "mubsir-modal-overlay is-open"

MESSAGE = "insider-action-message"
NO_MATCHES = "No matching insiders found."

KEEP_FILTERS = [no_update] * len(FILTER_FIELDS)
NO_FILTER_ERRORS = [""] * len(FILTER_FIELDS)
NO_FORM_ERRORS = [""] * len(FORM_FIELDS)


def _errors_for(fields, errors):
    return [errors.get(field, "") for field in fields]


def _table(insiders, filtered):
    """(table, empty-state text, summary) for a result set."""
    empty = "" if insiders else NO_MATCHES if filtered else "No insiders found."
    return insider_table(insiders), empty, records_summary(len(insiders), filtered)


KEEP_TABLE = (no_update, no_update, no_update)


def _failure(error):
    """(message, class, *table). Denied access empties the table."""
    message = error_message(error)
    denied = isinstance(error, InsiderAccessDenied)
    return (
        message,
        f"{MESSAGE} error",
        *((insider_table(), message, "") if denied else KEEP_TABLE),
    )


def register_insider_management_callbacks(app):

    # ======================================================
    # RECORDS: page load, Apply Filters, Clear Filters
    # ======================================================

    @app.callback(
        Output("insider-table-container", "children"),
        Output("insider-empty", "children"),
        Output("insider-count", "children"),
        Output("insider-action-message", "children"),
        Output("insider-action-message", "className"),
        Output("insider-applied-filters", "data"),
        *[Output(f"insider-filter-{field}", "value") for field in FILTER_FIELDS],
        *[Output(f"insider-filter-error-{field}", "children") for field in FILTER_FIELDS],
        Input("insider-apply-filters", "n_clicks"),
        Input("insider-clear-filters", "n_clicks"),
        # Filter values are State: editing them never runs this callback.
        *[State(f"insider-filter-{field}", "value") for field in FILTER_FIELDS],
        running=[
            (Output("insider-apply-filters", "disabled"), True, False),
            (Output("insider-apply-filters", "children"), "Loading…", "Apply Filters"),
            (Output("insider-clear-filters", "disabled"), True, False),
        ],
    )
    def update_records(_apply_clicks, _clear_clicks, *values):
        triggered = ctx.triggered_id

        try:
            if triggered == "insider-apply-filters":
                filters, insiders = apply_filters(dict(zip(FILTER_FIELDS, values)))
                return (
                    *_table(insiders, True), "", MESSAGE, filters,
                    *KEEP_FILTERS, *NO_FILTER_ERRORS,
                )

            # Page load, or Clear Filters.
            cleared = triggered == "insider-clear-filters"
            insiders = get_initial_insiders()
            return (
                *_table(insiders, False), "", MESSAGE, {},
                *([None] * len(FILTER_FIELDS) if cleared else KEEP_FILTERS),
                *NO_FILTER_ERRORS,
            )

        except InsiderValidationError as exc:
            # Keep the displayed records and the filters that produced them.
            return (
                *KEEP_TABLE,
                exc.message, f"{MESSAGE} info" if exc.message else MESSAGE,
                no_update, *KEEP_FILTERS, *_errors_for(FILTER_FIELDS, exc.errors),
            )
        except Exception as exc:
            message, message_class, *table = _failure(exc)
            if triggered is None:
                table = [insider_table(), message, ""]
            return (
                *table, message, message_class,
                no_update, *KEEP_FILTERS, *NO_FILTER_ERRORS,
            )

    # ======================================================
    # ACCOUNT STATUS: ask for confirmation
    # ======================================================

    @app.callback(
        Output("insider-modal", "className"),
        Output("insider-modal-title", "children"),
        Output("insider-modal-message", "children"),
        Output("insider-modal-confirm", "children"),
        Output("insider-modal-confirm", "className"),
        Output("insider-pending-action", "data"),
        Output("insider-action-message", "children", allow_duplicate=True),
        Output("insider-action-message", "className", allow_duplicate=True),
        # Cleared after every click, so the same button can be used again.
        Output("insider-table", "active_cell"),
        Output("insider-table", "selected_cells"),
        Input("insider-table", "active_cell"),
        Input("insider-modal-cancel", "n_clicks"),
        prevent_initial_call=True,
    )
    def request_status_change(active_cell, _cancel_clicks):
        keep = [no_update] * 4

        if ctx.triggered_id == "insider-modal-cancel":
            return MODAL_CLOSED, *keep, None, no_update, no_update, None, []

        if (
            not isinstance(active_cell, dict)
            or active_cell.get("column_id") != ACTION_COLUMN
        ):
            raise PreventUpdate

        employee_id = active_cell.get("row_id")

        try:
            insider, new_status = prepare_status_change(employee_id)
        except InsiderValidationError as exc:
            return (
                MODAL_CLOSED, *keep, None,
                exc.message, f"{MESSAGE} info", None, [],
            )
        except Exception as exc:
            message, message_class, *_ = _failure(exc)
            return MODAL_CLOSED, *keep, None, message, message_class, None, []

        activate = new_status == "Active"
        verb = "Activate" if activate else "Deactivate"
        return (
            MODAL_OPEN,
            f"{verb} Account",
            f"Are you sure you want to {verb.lower()} the account of "
            f"{insider['full_name']} ({insider['user_id']})?",
            verb,
            "mubsir-modal-confirm-btn "
            + ("insider-confirm-activate" if activate else "is-danger"),
            {
                "employee_id": employee_id,
                "new_status": new_status,
                "row": active_cell.get("row"),
            },
            "",
            MESSAGE,
            None,
            [],
        )

    # ======================================================
    # ACCOUNT STATUS: confirmed
    # ======================================================

    @app.callback(
        Output("insider-modal", "className", allow_duplicate=True),
        Output("insider-pending-action", "data", allow_duplicate=True),
        Output("insider-action-message", "children", allow_duplicate=True),
        Output("insider-action-message", "className", allow_duplicate=True),
        Output("insider-table-container", "children", allow_duplicate=True),
        Output("insider-empty", "children", allow_duplicate=True),
        Output("insider-count", "children", allow_duplicate=True),
        Input("insider-modal-confirm", "n_clicks"),
        State("insider-pending-action", "data"),
        State("insider-applied-filters", "data"),
        prevent_initial_call=True,
        running=[
            (Output("insider-modal-confirm", "disabled"), True, False),
            (Output("insider-modal-cancel", "disabled"), True, False),
        ],
    )
    def confirm_status_change(n_clicks, pending, applied_filters):
        if not n_clicks:
            raise PreventUpdate

        pending = pending if isinstance(pending, dict) else {}

        try:
            insider, changed = change_status(
                pending.get("employee_id"), pending.get("new_status")
            )
        except InsiderValidationError as exc:
            return (
                MODAL_CLOSED, None, exc.message, f"{MESSAGE} error", *KEEP_TABLE,
            )
        except Exception as exc:
            return MODAL_CLOSED, None, *_failure(exc)

        status = insider["account_status"]
        if changed:
            message = (
                "Account activated successfully."
                if status == "Active"
                else "Account deactivated successfully."
            )
            message_class = f"{MESSAGE} success"
        else:
            message = f"This account is already {status}."
            message_class = f"{MESSAGE} info"

        table = KEEP_TABLE
        status_filter = (
            applied_filters.get("account_status")
            if isinstance(applied_filters, dict)
            else None
        )
        if status_filter and status_filter != status:
            # The insider no longer matches the applied status filter.
            try:
                table = _table(get_current_view(applied_filters), True)
            except Exception as exc:
                message = f"{message} The list could not be refreshed."
                error_message(exc)
        elif validate_integer(pending.get("row"), minimum=0):
            # Only the affected row is redrawn; no list query is needed.
            row = Patch()
            row[int(pending["row"])] = insider_record(insider)
            set_props("insider-table", {"data": row})

        return MODAL_CLOSED, None, message, message_class, *table

    # ======================================================
    # ADD INSIDER: open / close
    # ======================================================

    @app.callback(
        Output("insider-add-modal", "className"),
        Output("insider-add-message", "children"),
        *[Output(f"insider-add-{field}", "value") for field in FORM_FIELDS],
        *[Output(f"insider-add-error-{field}", "children") for field in FORM_FIELDS],
        Output("insider-action-message", "children", allow_duplicate=True),
        Output("insider-action-message", "className", allow_duplicate=True),
        Input("insider-add-open", "n_clicks"),
        Input("insider-add-cancel", "n_clicks"),
        prevent_initial_call=True,
    )
    def toggle_add_form(_open_clicks, _cancel_clicks):
        empty = [None] * len(FORM_FIELDS)

        if ctx.triggered_id != "insider-add-open":
            return (
                MODAL_CLOSED, "", *empty, *NO_FORM_ERRORS, no_update, no_update,
            )

        try:
            require_admin()
        except Exception as exc:
            message, message_class, *_ = _failure(exc)
            return (
                MODAL_CLOSED, "", *empty, *NO_FORM_ERRORS, message, message_class,
            )
        return MODAL_OPEN, "", *empty, *NO_FORM_ERRORS, "", MESSAGE

    # ======================================================
    # ADD INSIDER: submit
    # ======================================================

    @app.callback(
        Output("insider-add-modal", "className", allow_duplicate=True),
        Output("insider-add-message", "children", allow_duplicate=True),
        *[
            Output(f"insider-add-error-{field}", "children", allow_duplicate=True)
            for field in FORM_FIELDS
        ],
        Output("insider-action-message", "children", allow_duplicate=True),
        Output("insider-action-message", "className", allow_duplicate=True),
        Output("insider-table-container", "children", allow_duplicate=True),
        Output("insider-empty", "children", allow_duplicate=True),
        Output("insider-count", "children", allow_duplicate=True),
        Input("insider-add-submit", "n_clicks"),
        *[State(f"insider-add-{field}", "value") for field in FORM_FIELDS],
        State("insider-applied-filters", "data"),
        prevent_initial_call=True,
        running=[
            (Output("insider-add-submit", "disabled"), True, False),
            (Output("insider-add-submit", "children"), "Adding…", "Add Insider"),
            (Output("insider-add-cancel", "disabled"), True, False),
        ],
    )
    def submit_insider(n_clicks, *args):
        if not n_clicks:
            raise PreventUpdate

        *values, applied_filters = args
        keep = [no_update] * 5

        try:
            employee_id = add_insider(dict(zip(FORM_FIELDS, values)))
        except InsiderValidationError as exc:
            return (
                no_update, exc.message,
                *_errors_for(FORM_FIELDS, exc.errors), *keep,
            )
        except Exception as exc:
            return no_update, error_message(exc), *NO_FORM_ERRORS, *keep

        message = "Insider added successfully."
        table = KEEP_TABLE
        try:
            insiders = get_current_view(applied_filters)
            table = _table(insiders, bool(applied_filters))
            if all(item["employee_id"] != employee_id for item in insiders):
                message += " It does not match the applied filters, so it is not listed."
        except Exception as exc:
            # The insider was saved; only refreshing the list failed.
            error_message(exc)
            message += " The list could not be refreshed."

        return (
            MODAL_CLOSED, "", *NO_FORM_ERRORS,
            message, f"{MESSAGE} success", *table,
        )
