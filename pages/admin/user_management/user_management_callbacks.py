
import logging
from uuid import uuid4

from dash import Input, Output, State, ALL, ctx, no_update, set_props
from flask import session

from pages.admin.user_management.user_management_page import (
    USER_COLUMNS,
    pending_requests_table,
    sort_button_class,
    system_users_rows,
    users_count_text,
)

from pages.admin.user_management.user_management_service import (
    USER_FILTERS,
    clean_users_view,
    decide_request,
    get_pending_requests,
    get_pending_requests_with_total,
    get_system_users,
    get_pending_requests_validation_message,
    get_user_filters_validation_message,
    paginate_users,
)

from database.data_access import is_admin


logger = logging.getLogger(__name__)

SORT_COLUMNS = [column for column, _ in USER_COLUMNS]

# Mubsir is a prototype: this states an assumption. No email is sent.
REQUEST_ACCEPTED_MESSAGE = (
    "Registration request accepted successfully. We assume that the "
    "Username has been sent to the analyst's registered email address "
    "and that this ID will be used as their username to log in to the system."
)


def register_user_management_callbacks(app):

    @app.callback(
        Output("pending-request-message", "children"),
        Output("pending-request-message", "className"),
        Output("admin-pending-requests-table", "children"),
        # Asks update_system_users to reload the users list.
        Output("users-refresh", "data"),

        Output("user-request-modal-title", "children"),
        Output("user-request-modal-message", "children"),
        Output("user-request-modal", "className"),
        Output("user-request-modal-confirm", "children"),
        Output("user-request-modal-confirm", "className"),
        Output("user-request-pending-action", "data"),

        Input(
            {"type": "approve-request-btn", "index": ALL},
            "n_clicks",
        ),

        Input(
            {"type": "reject-request-btn", "index": ALL},
            "n_clicks",
        ),

        Input("user-request-modal-cancel", "n_clicks"),
        Input("user-request-modal-confirm", "n_clicks"),

        State("pending-request-search", "value"),
        State("user-request-pending-action", "data"),

        prevent_initial_call=True,
        running=[
            (Output("user-request-modal-confirm", "disabled"), True, False),
        ],
    )
    def handle_signup_request(
        approve_clicks,
        reject_clicks,
        cancel_clicks,
        confirm_clicks,
        search_value,
        pending_action,
    ):

        # Redrawing the list (search results, a processed request) also fires
        # this callback for the new buttons. Only a real click may continue.
        if not ctx.triggered or not ctx.triggered[0].get("value"):
            return (no_update,) * 10

        triggered = ctx.triggered_id

        closed_modal = "mubsir-modal-overlay"

        # ----------------------------------
        # CANCEL ACTION
        # ----------------------------------

        if triggered == "user-request-modal-cancel":

            return (
                no_update,
                no_update,
                no_update,
                no_update,
                no_update,
                no_update,
                closed_modal,
                no_update,
                no_update,
                None,
            )

        # ----------------------------------
        # CONFIRM ACTION
        # ----------------------------------

        if triggered == "user-request-modal-confirm":

            if not isinstance(pending_action, dict):
                return (
                    "No pending action found.",
                    "user-request-message error",
                    no_update,
                    no_update,
                    no_update,
                    no_update,
                    closed_modal,
                    no_update,
                    no_update,
                    None,
                )

            if not is_admin():
                return (
                    "Administrator access required.",
                    "user-request-message error",
                    no_update,
                    no_update,
                    no_update,
                    no_update,
                    closed_modal,
                    no_update,
                    no_update,
                    None,
                )

            user_id = pending_action.get("user_id")
            action_type = pending_action.get("action")

            if (
                not user_id
                or action_type not in ("approve", "reject")
            ):
                return (
                    "Invalid pending action.",
                    "user-request-message error",
                    no_update,
                    no_update,
                    no_update,
                    no_update,
                    closed_modal,
                    no_update,
                    no_update,
                    None,
                )

            if action_type == "approve":

                success_message = REQUEST_ACCEPTED_MESSAGE

                failure_message = (
                    "Unable to approve this request. "
                    "It may have already been processed, "
                    "or its registration information may not be valid."
                )

            else:

                success_message = (
                    "Registration request rejected."
                )

                failure_message = (
                    "Unable to reject this request. "
                    "It may have already been processed."
                )

            # The decision and its audit record are saved together.
            try:
                success = decide_request(
                    action_type, user_id, session.get("user_id")
                )
            except Exception:
                logger.exception("Registration request could not be processed.")
                success = False

            if success:

                message = success_message
                message_class = "user-request-message success"

                if action_type == "approve":
                    # Shown as a notification instead of under the list.
                    set_props(
                        "user-request-banner-message",
                        {"children": message},
                    )
                    set_props("user-request-banner", {"hidden": False})
                    message = ""

            else:

                message = failure_message
                message_class = "user-request-message error"

            # Keep showing the results of the search that is still typed in.
            # One read gives both the shown rows and the pending count.
            searching = bool(
                search_value
                and search_value.strip()
                and not get_pending_requests_validation_message(search_value)
            )
            pending, total = get_pending_requests_with_total(
                search_value if searching else None
            )

            set_props(
                "pending-count",
                {"children": f"{total} pending"},
            )

            return (
                message,
                message_class,
                pending_requests_table(pending, searching).children,
                uuid4().hex,
                no_update,
                no_update,
                closed_modal,
                no_update,
                no_update,
                None,
            )

        # ----------------------------------
        # REQUEST APPROVE / REJECT
        # ----------------------------------

        if isinstance(triggered, dict):

            if not is_admin():
                return (
                    "Administrator access required.",
                    "user-request-message error",
                    no_update,
                    no_update,
                    no_update,
                    no_update,
                    no_update,
                    no_update,
                    no_update,
                    None,
                )

            # A new action starts: the previous notification is out of date.
            set_props("user-request-banner", {"hidden": True})

            user_id = triggered.get("index")
            button_type = triggered.get("type")

            if not user_id:
                return (no_update,) * 10

            if button_type == "approve-request-btn":

                action_type = "approve"
                title = "Approve Registration Request"
                button_label = "Approve"
                button_class = "mubsir-modal-confirm-btn"

            elif button_type == "reject-request-btn":

                action_type = "reject"
                title = "Reject Registration Request"
                button_label = "Reject"
                button_class = (
                    "mubsir-modal-confirm-btn is-danger"
                )

            else:
                return (no_update,) * 10

            requests = get_pending_requests()

            selected = next(
                (
                    item
                    for item in requests
                    if item.get("user_id") == user_id
                ),
                None,
            )

            if not selected:
                return (
                    "Registration request not found.",
                    "user-request-message error",
                    pending_requests_table(requests).children,
                    no_update,
                    no_update,
                    no_update,
                    no_update,
                    no_update,
                    no_update,
                    None,
                )

            full_name = selected.get("full_name") or "this user"

            message = (
                f"Are you sure you want to {action_type} "
                f"the registration request of {full_name}?"
            )

            return (
                "",
                "user-request-message",
                no_update,
                no_update,
                title,
                message,
                "mubsir-modal-overlay is-open",
                button_label,
                button_class,
                {
                    "user_id": user_id,
                    "action": action_type,
                },
            )

        return (no_update,) * 10

    @app.callback(
        Output("user-request-banner", "hidden"),
        Input("user-request-banner-close", "n_clicks"),
        prevent_initial_call=True,
    )
    def close_accepted_banner(n_clicks):
        return True if n_clicks else no_update

    # ======================================================
    # SEARCH PENDING REQUESTS (while typing)
    # ======================================================

    @app.callback(
        Output("pending-request-message", "children", allow_duplicate=True),
        Output("pending-request-message", "className", allow_duplicate=True),
        Output(
            "admin-pending-requests-table", "children", allow_duplicate=True
        ),
        Input("pending-request-search", "value"),
        prevent_initial_call=True,
    )
    def search_pending_requests(search_value):

        if not is_admin():
            return (
                "Administrator access required.",
                "user-request-message error",
                no_update,
            )

        validation_message = get_pending_requests_validation_message(
            search_value
        )

        if validation_message:
            return (
                validation_message,
                "user-request-message error",
                no_update,
            )

        pending = get_pending_requests(search=search_value)
        searching = bool((search_value or "").strip())

        return (
            "",
            "user-request-message",
            pending_requests_table(pending, searching).children,
        )

    # ======================================================
    # SYSTEM USERS: filters, sorting and pages
    # ======================================================

    @app.callback(
        Output("admin-users-rows", "children"),
        Output("users-count", "children"),
        Output("users-page-label", "children"),
        Output("users-prev", "disabled"),
        Output("users-next", "disabled"),
        Output("users-message", "children"),
        Output("users-view", "data"),
        *[
            Output(f"users-sort-{column}", "className")
            for column in SORT_COLUMNS
        ],
        *[Output(f"users-filter-{field}", "value") for field in USER_FILTERS],

        *[Input(f"users-filter-{field}", "value") for field in USER_FILTERS],
        Input("users-clear-filters", "n_clicks"),
        Input("users-prev", "n_clicks"),
        Input("users-next", "n_clicks"),
        Input("users-refresh", "data"),
        *[
            Input(f"users-sort-{column}", "n_clicks")
            for column in SORT_COLUMNS
        ],

        State("users-view", "data"),
        prevent_initial_call=True,
    )
    def update_system_users(*args):

        values = dict(zip(USER_FILTERS, args))
        triggered = ctx.triggered_id

        keep_sort = [no_update] * len(SORT_COLUMNS)
        keep_filters = [no_update] * len(USER_FILTERS)

        if not is_admin():
            return (
                [], "", "", True, True,
                "Administrator access required.",
                no_update, *keep_sort, *keep_filters,
            )

        view = clean_users_view(args[-1])
        new_filters = keep_filters

        if triggered == "users-clear-filters":
            values = {}
            view["page"] = 1
            # A cleared text field must be empty text, a cleared list None.
            new_filters = [
                "" if field in ("username", "full_name") else None
                for field in USER_FILTERS
            ]

        elif triggered == "users-prev":
            view["page"] -= 1

        elif triggered == "users-next":
            view["page"] += 1

        elif triggered != "users-refresh":
            # A filter or the sorting changed: start again at the first page.
            view["page"] = 1

            column = str(triggered).removeprefix("users-sort-")

            if column in SORT_COLUMNS:
                reverse = view["sort"] == column and view["direction"] == "asc"
                view["sort"] = column
                view["direction"] = "desc" if reverse else "asc"

        validation_message = get_user_filters_validation_message(values)

        if validation_message:
            return (
                *([no_update] * 5),
                validation_message,
                no_update, *keep_sort, *keep_filters,
            )

        filtered = any(
            (value or "").strip() for value in values.values()
        )

        users = get_system_users(values, view)
        rows, page, pages = paginate_users(users, view["page"])
        view["page"] = page

        return (
            system_users_rows(rows, filtered),
            users_count_text(len(users), filtered),
            f"Page {page} of {pages}",
            page <= 1,
            page >= pages,
            "",
            view,
            *[sort_button_class(column, view) for column in SORT_COLUMNS],
            *new_filters,
        )
