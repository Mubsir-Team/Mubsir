
from dash import html, dcc
from components.Confirmation_modal import confirmation_modal
from pages.admin.user_management.user_management_service import (
    ACCOUNT_STATES,
    DEFAULT_USERS_VIEW,
    USER_FILTER_MFA_STATUSES,
    USER_FILTER_REGISTRATION_STATUSES,
    SEARCH_MAX_LENGTH,
    USER_ROLES,
    format_mfa_status,
    get_system_users,
    get_pending_requests,
    get_account_security_summary,
    paginate_users,
)


# Column id (also the sort key) and heading, in display order.
USER_COLUMNS = (
    ("username", "Username"),
    ("full_name", "Full Name"),
    ("email", "Email"),
    ("role", "Role"),
    ("account_state", "Account Status"),
    ("status", "Registration Status"),
    ("mfa_status", "MFA"),
    ("created_at", "Created At"),
)

# Badge colour of each known status. Text that comes from the database is never
# used to build a class name.
BADGE_CLASSES = {
    "Active": "positive",
    "Enabled": "positive",
    "Pending": "waiting",
    "Pending Setup": "waiting",
    "Reset Required": "waiting",
    "Rejected": "negative",
    "Suspended": "negative",
}


def security_summary_card(label, value, description, accent):

    return html.Div(
        [
            html.Div(
                className="user-security-accent",
                style={"backgroundColor": accent},
            ),
            html.Div(
                [
                    html.P(
                        label,
                        className="user-security-label"
                    ),
                    html.H3(
                        f"{value:,}",
                        className="user-security-value"
                    ),
                    html.P(
                        description,
                        className="user-security-description"
                    ),
                ],
                className="user-security-content",
            ),
        ],
        className="user-security-card",
    )


def status_badge(label):
    return html.Span(
        str(label),
        className=f"user-badge {BADGE_CLASSES.get(label, 'neutral')}",
    )


def pending_requests_table(requests, searching=False):

    rows = []

    for request in requests:

        user_id = request.get("user_id")

        rows.append(
            html.Div(
                [
                    html.Div(
                        str(request.get("full_name") or "—"),
                        className="alert-cell",
                    ),
                    html.Div(
                        str(request.get("email") or "—"),
                        className="alert-cell",
                    ),
                    html.Div(
                        str(request.get("created_at") or "—"),
                        className="alert-cell",
                    ),
                    html.Div(
                        [
                            html.Button(
                                "Approve",
                                id={
                                    "type": "approve-request-btn",
                                    "index": user_id,
                                },
                                n_clicks=0,
                                className="primary-btn request-approve-btn",
                            ),
                            html.Button(
                                "Reject",
                                id={
                                    "type": "reject-request-btn",
                                    "index": user_id,
                                },
                                n_clicks=0,
                                className="secondary-btn request-reject-btn",
                            ),
                        ],
                        className="request-row-actions",
                    ),
                ],
                className="alert-table-row",
            )
        )

    return html.Div(
        [
            html.Div(
                [
                    html.Div("Full Name", className="alert-table-heading"),
                    html.Div("Email", className="alert-table-heading"),
                    html.Div("Requested At", className="alert-table-heading"),
                    html.Div("Actions", className="alert-table-heading"),
                ],
                className="alert-table-header",
            ),
            html.Div(
                rows if rows else [
                    html.Div(
                        "No pending requests match your search."
                        if searching
                        else "No pending registration requests.",
                        className="alert-empty-state",
                    )
                ],
                className="alert-table-body",
            ),
        ],
        id="admin-pending-requests-table",
        className="alert-table pending-requests-table",
    )


def system_users_rows(users, filtered=False):

    if not users:
        return [
            html.Div(
                "No users match the selected filters."
                if filtered
                else "No system users found.",
                className="alert-empty-state",
            )
        ]

    rows = []

    for user in users:

        account_state = user.get("account_state") or "—"
        registration = user.get("status") or "—"
        mfa_status = user.get("mfa_status") or "—"
        full_name = str(user.get("full_name") or "—")
        email = str(user.get("email") or "—")

        rows.append(
            html.Div(
                [
                    html.Div(
                        str(user.get("username") or "—"),
                        className="alert-cell user-cell-id",
                    ),
                    html.Div(
                        full_name,
                        title=full_name,
                        className="alert-cell user-cell-text",
                    ),
                    html.Div(
                        email,
                        title=email,
                        className="alert-cell user-cell-text",
                    ),
                    html.Div(
                        str(user.get("role") or "—"),
                        className="alert-cell",
                    ),
                    html.Div(status_badge(account_state), className="alert-cell"),
                    html.Div(status_badge(registration), className="alert-cell"),
                    html.Div(status_badge(mfa_status), className="alert-cell"),
                    html.Div(
                        str(user.get("created_at") or "—"),
                        className="alert-cell",
                    ),
                ],
                className="alert-table-row",
            )
        )

    return rows


def sort_button_class(column, view):
    if column != view["sort"]:
        return "users-sort-btn"

    return f"users-sort-btn is-{view['direction']}"


def users_count_text(count, filtered):
    noun = "user" if count == 1 else "users"
    return f"{count:,} matching {noun}" if filtered else f"{count:,} {noun}"


def system_users_table(users):
    """Static headings (sort buttons) above the rows, which callbacks replace."""

    return html.Div(
        [
            html.Div(
                [
                    html.Div(
                        html.Button(
                            label,
                            id=f"users-sort-{column}",
                            n_clicks=0,
                            type="button",
                            title=f"Sort by {label}",
                            className=sort_button_class(
                                column, DEFAULT_USERS_VIEW
                            ),
                        ),
                        className="alert-table-heading",
                    )
                    for column, label in USER_COLUMNS
                ],
                className="alert-table-header",
            ),
            html.Div(
                system_users_rows(users),
                id="admin-users-rows",
                className="alert-table-body",
            ),
        ],
        id="admin-users-table",
        className="alert-table system-users-table",
    )


def _filter_field(field, label, control):
    return html.Div(
        [
            html.Label(
                label,
                htmlFor=f"users-filter-{field}",
                className="user-field-label",
            ),
            control,
        ],
        className="users-filter-field",
    )


def _filter_dropdown(field, label, options):
    return _filter_field(
        field,
        label,
        dcc.Dropdown(
            id=f"users-filter-{field}",
            options=options,
            placeholder="All",
            searchable=False,
            clearable=True,
            className="users-filter-dropdown",
        ),
    )


def _filter_text(field, label, placeholder):
    return _filter_field(
        field,
        label,
        dcc.Input(
            id=f"users-filter-{field}",
            type="text",
            value="",
            placeholder=placeholder,
            # Results follow the typing: sent once the user pauses briefly.
            debounce=0.3,
            maxLength=SEARCH_MAX_LENGTH,
            autoComplete="off",
            className="users-filter-input",
        ),
    )


def users_filters():
    return html.Div(
        [
            html.Div(
                [
                    _filter_text(
                        "full_name", "Full Name", "Search by name..."
                    ),
                    _filter_text(
                        "username", "Username", "Search by username..."
                    ),
                    _filter_dropdown("role", "Role", list(USER_ROLES)),
                    _filter_dropdown(
                        "account_state", "Account Status", list(ACCOUNT_STATES)
                    ),
                    _filter_dropdown(
                        "status",
                        "Registration Status",
                        list(USER_FILTER_REGISTRATION_STATUSES),
                    ),
                    _filter_dropdown(
                        "mfa_status",
                        "Two-Factor Authentication",
                        [
                            {"label": format_mfa_status(value), "value": value}
                            for value in USER_FILTER_MFA_STATUSES
                        ],
                    ),
                ],
                className="users-filters-grid",
            ),
            html.Div(
                [
                    html.Div(
                        "",
                        id="users-message",
                        className="user-request-message error",
                        role="alert",
                    ),
                    html.Button(
                        "Clear Filters",
                        id="users-clear-filters",
                        n_clicks=0,
                        type="button",
                        className="secondary-btn",
                    ),
                ],
                className="users-filters-footer",
            ),
        ],
        className="users-filters",
    )


def users_pager(page, pages):
    return html.Div(
        [
            html.Button(
                "Previous",
                id="users-prev",
                n_clicks=0,
                type="button",
                disabled=page <= 1,
                className="secondary-btn",
            ),
            html.Span(
                f"Page {page} of {pages}",
                id="users-page-label",
                className="users-page-label",
            ),
            html.Button(
                "Next",
                id="users-next",
                n_clicks=0,
                type="button",
                disabled=page >= pages,
                className="secondary-btn",
            ),
        ],
        className="users-pager",
    )


def loading(children):
    return dcc.Loading(
        children,
        type="circle",
        color="#087EAD",
        delay_show=300,
        overlay_style={"visibility": "visible", "opacity": 0.45},
    )


def request_accepted_banner():
    """Same notification as the global error banner, in its success colours."""

    return html.Div(
        [
            html.Div(
                [
                    html.Strong("Registration Request Accepted"),
                    html.Button(
                        "×",
                        id="user-request-banner-close",
                        n_clicks=0,
                        type="button",
                        className="global-error-close",
                    ),
                ],
                className="global-error-header",
            ),
            html.P(
                "",
                id="user-request-banner-message",
                className="global-error-message",
            ),
        ],
        id="user-request-banner",
        hidden=True,
        role="status",
        className="global-error-banner user-request-banner",
    )


def user_management_page():

    users = get_system_users()
    pending_requests = get_pending_requests()
    users_on_page, page, pages = paginate_users(users, DEFAULT_USERS_VIEW["page"])

    security_summary = get_account_security_summary(users)

    return html.Div(
        [
            request_accepted_banner(),

            html.Div(
                [
                    html.H1(
                        "User Management",
                        className="page-title",
                    ),
                    html.P(
                        "Manage MUBSIR system accounts and access permissions.",
                        className="muted",
                    ),
                ],
                className="user-management-header",
            ),

            html.Section(
                [
                    html.H2(
                        "Account Security Overview",
                        className="user-section-title",
                    ),
                    html.Div(
                        [
                            security_summary_card(
                                "Total Accounts",
                                security_summary["total_users"],
                                "Registered system accounts",
                                "#087EAD",
                            ),
                            security_summary_card(
                                "Active Accounts",
                                security_summary["active_accounts"],
                                "Accounts currently active",
                                "#0D9F9A",
                            ),
                            security_summary_card(
                                "Inactive Accounts",
                                security_summary["inactive_accounts"],
                                "Accounts currently inactive",
                                "#81939D",
                            ),
                            security_summary_card(
                                "MFA Enabled",
                                security_summary["enabled_mfa"],
                                "Accounts with MFA enabled",
                                "#0D9F9A",
                            ),
                            security_summary_card(
                                "Pending MFA",
                                security_summary["pending_mfa"],
                                "Accounts awaiting MFA setup",
                                "#D99025",
                            ),
                        ],
                        className="user-security-grid",
                    ),
                ],
                className="user-management-section",
            ),

            html.Section(
                [
                    html.Div(
                        [
                            html.Div(
                                [
                                    html.H2(
                                        "Pending Registration Requests",
                                        className="user-section-title",
                                    ),
                                    html.P(
                                        "Review and process new account registration requests.",
                                        className="user-section-description",
                                    ),
                                ],
                                className="user-section-heading",
                            ),
                            html.Div(
                                [
                                    html.Span(
                                        f"{len(pending_requests)} pending",
                                        id="pending-count",
                                        className="pending-count",
                                    ),
                                ],
                                className="user-section-meta",
                            ),
                        ],
                        className="user-section-top",
                    ),

                    html.Div(
                        [
                            dcc.Input(
                                id="pending-request-search",
                                type="text",
                                placeholder="Search by name or email...",
                                # Results follow the typing: sent once the
                                # user pauses briefly.
                                debounce=0.3,
                                maxLength=SEARCH_MAX_LENGTH,
                                autoComplete="off",
                                className="pending-request-search-input",
                            ),
                        ],
                        className="pending-request-search",
                    ),

                    loading(pending_requests_table(pending_requests)),

                    html.Div(
                        id="pending-request-message",
                        className="user-request-message",
                    ),
                    
                    confirmation_modal("user-request"),

                    dcc.Store(
                        id="user-request-pending-action",
                        data=None,
                    ),
                ],
                className="panel user-management-panel pending-requests-panel",
            ),

            html.Section(
                [
                    html.Div(
                        [
                            html.Div(
                                [
                                    html.H2(
                                        "System Users",
                                        className="user-section-title",
                                    ),
                                    html.P(
                                        "View registered users, account status, roles, and MFA configuration.",
                                        className="user-section-description",
                                    ),
                                ],
                                className="user-section-heading",
                            ),
                            html.Div(
                                html.Span(
                                    users_count_text(len(users), False),
                                    id="users-count",
                                    className="users-count",
                                ),
                                className="user-section-meta",
                            ),
                        ],
                        className="user-section-top",
                    ),

                    users_filters(),

                    loading(system_users_table(users_on_page)),

                    users_pager(page, pages),

                    dcc.Store(id="users-view", data=DEFAULT_USERS_VIEW),
                    dcc.Store(id="users-refresh", data=None),
                ],
                className="panel user-management-panel system-users-panel",
            ),
        ],
        className="admin-page user-management-page",
    )
