from uuid import uuid4

from dash import dash_table, dcc, html

from components.Confirmation_modal import confirmation_modal
from pages.admin.insider_management.insider_management_service import (
    ACCOUNT_STATUSES,
    FIELD_LABELS,
    error_message,
    get_departments,
)


# --------------------------------------------------------------------------
# TABLE
# --------------------------------------------------------------------------

TABLE_COLUMNS = (
    ("employee_id", "Employee ID", "92px"),
    ("user_id", "User ID", "88px"),
    ("full_name", "Full Name", "185px"),
    ("email", "Email", "225px"),
    ("department", "Department", "180px"),
    ("account_status", "Status", "105px"),
    ("action", "Action", "122px"),
)
ACTION_COLUMN = "action"


# Fixed Markdown text, never user input: bold is drawn green and italic red by
# insider_management.css. (Conditional styles with filter_query make DataTable
# fail when a row is clicked after scrolling a virtualized table.)
STATUS_LABELS = {"Active": "**Active**", "Inactive": "*Inactive*"}
ACTION_LABELS = {"Active": "*Deactivate*", "Inactive": "**Activate**"}


def insider_record(insider):
    """One table row. DataTable reports `id` as row_id when a cell is clicked."""
    status = insider["account_status"]
    return {
        "id": insider["employee_id"],
        "employee_id": insider["employee_id"],
        "user_id": insider["user_id"],
        "full_name": insider["full_name"],
        "email": insider["email"],
        "department": insider["department"],
        "account_status": STATUS_LABELS.get(status, "Unknown"),
        ACTION_COLUMN: ACTION_LABELS.get(status, ""),
    }


def insider_table(insiders=()):
    """
    Dash's own DataTable: the whole result set is sent once and only the visible
    rows are drawn, so thousands of matches stay responsive. Sorting, filtering,
    paging and editing are off: the server decides what is listed.

    The unique key makes every result set a new table that starts at the top. A
    reused table keeps its scroll position and fails if the new result is shorter.
    """
    table = dash_table.DataTable(
        id="insider-table",
        columns=[
            {
                "id": column,
                "name": name,
                "presentation": (
                    "markdown" if column in ("account_status", ACTION_COLUMN)
                    else "input"
                ),
            }
            for column, name, _ in TABLE_COLUMNS
        ],
        markdown_options={"html": False, "link_target": "_blank"},
        data=[insider_record(insider) for insider in insiders],
        page_action="none",
        virtualization=True,
        fixed_rows={"headers": True},
        editable=False,
        cell_selectable=True,
        style_as_list_view=True,
        style_table={"height": "auto", "maxHeight": "890px", "overflowX": "auto"},
        style_cell={
            "textAlign": "left",
            "height": "54px",
            "overflow": "hidden",
            "textOverflow": "ellipsis",
            "whiteSpace": "nowrap",
        },
        style_cell_conditional=[
            {
                "if": {"column_id": column},
                "width": width, "minWidth": width, "maxWidth": width,
            }
            for column, _, width in TABLE_COLUMNS
        ],
    )
    return html.Div(table, key=uuid4().hex)


def records_summary(count, filtered):
    if filtered:
        noun = "insider" if count == 1 else "insiders"
        return f"{count:,} matching {noun}"
    return f"Showing the first {count} insiders (newest first)"


# --------------------------------------------------------------------------
# FIELDS
# --------------------------------------------------------------------------

def _field(prefix, field, control, hint=None):
    return html.Div(
        [
            html.Label(
                FIELD_LABELS[field],
                htmlFor=f"{prefix}-{field}",
                className="field-label",
            ),
            control,
            html.Div(hint, className="insider-field-hint") if hint else None,
            html.Div(
                "",
                id=f"{prefix}-error-{field}",
                className="insider-field-error",
                role="alert",
            ),
        ],
        className="insider-field",
    )


def _text_input(prefix, field, placeholder, max_length):
    # Values are only read as State, so typing never reaches the server.
    return dcc.Input(
        id=f"{prefix}-{field}",
        type="text",
        placeholder=placeholder,
        maxLength=max_length,
        autoComplete="off",
        className="insider-text-input",
    )


def _dropdown(prefix, field, options, placeholder, searchable):
    return dcc.Dropdown(
        id=f"{prefix}-{field}",
        options=options,
        placeholder=placeholder,
        searchable=searchable,
        clearable=True,
        className="insider-dropdown",
    )


# --------------------------------------------------------------------------
# PAGE SECTIONS
# --------------------------------------------------------------------------

def _filter_section(departments):
    prefix = "insider-filter"
    return html.Section(
        [
            html.Div(
                [
                    html.H2("Search & Filters"),
                    html.P(
                        "Set one or more filters, then select Apply Filters "
                        "to see every matching insider.",
                        className="muted",
                    ),
                ],
                className="insider-section-heading",
            ),
            html.Div(
                [
                    _field(
                        prefix, "full_name",
                        _text_input(prefix, "full_name", "e.g. first or last name", 100),
                        "Whole words, in any order",
                    ),
                    _field(
                        prefix, "email",
                        _text_input(prefix, "email", "name@company.com", 254),
                        "Complete email address",
                    ),
                    _field(
                        prefix, "user_id",
                        _text_input(prefix, "user_id", "e.g. ABC0123", 50),
                        "All or part of the ID",
                    ),
                    _field(
                        prefix, "department",
                        _dropdown(prefix, "department", departments, "All departments", True),
                    ),
                    _field(
                        prefix, "account_status",
                        _dropdown(
                            prefix, "account_status", list(ACCOUNT_STATUSES),
                            "All statuses", False,
                        ),
                    ),
                ],
                className="insider-filters-grid",
            ),
            html.Div(
                [
                    html.Button(
                        "Clear Filters",
                        id="insider-clear-filters",
                        n_clicks=0,
                        type="button",
                        className="secondary-btn",
                    ),
                    html.Button(
                        "Apply Filters",
                        id="insider-apply-filters",
                        n_clicks=0,
                        type="button",
                        className="primary-btn",
                    ),
                ],
                className="insider-filter-actions",
            ),
        ],
        className="panel insider-filter-panel",
    )


def _directory_section():
    return html.Section(
        [
            html.Div(
                [
                    html.H2("Employee Directory"),
                    html.Span("", id="insider-count", className="insider-count"),
                ],
                className="insider-directory-heading",
            ),
            dcc.Loading(
                html.Div(
                    [
                        html.Div(
                            insider_table(),
                            id="insider-table-container",
                            className="insider-table-container",
                        ),
                        html.Div(
                            "Loading insiders…",
                            id="insider-empty",
                            className="insider-empty",
                        ),
                    ],
                    className="insider-table-wrap",
                ),
                type="circle",
                color="#087EAD",
                overlay_style={"visibility": "visible", "opacity": 0.45},
            ),
        ],
        className="panel insider-directory-panel",
    )


def _add_insider_modal(departments):
    prefix = "insider-add"
    return html.Div(
        html.Div(
            [
                html.H3(
                    "Add Insider",
                    id="insider-add-title",
                    className="mubsir-modal-title",
                ),
                html.P(
                    "The account is created with Active status. "
                    "All fields are required.",
                    className="mubsir-modal-message",
                ),
                html.Div(
                    [
                        _field(
                            prefix, "user_id",
                            _text_input(prefix, "user_id", "e.g. ABC0123", 50),
                        ),
                        _field(
                            prefix, "full_name",
                            _text_input(prefix, "full_name", "Full name", 100),
                        ),
                        _field(
                            prefix, "email",
                            _text_input(prefix, "email", "name@company.com", 254),
                        ),
                        _field(
                            prefix, "department",
                            _dropdown(
                                prefix, "department", departments,
                                "Select a department", True,
                            ),
                        ),
                    ],
                    className="insider-add-fields",
                ),
                html.Div(
                    "",
                    id="insider-add-message",
                    className="insider-action-message error",
                    role="alert",
                ),
                html.Div(
                    [
                        html.Button(
                            "Cancel",
                            id="insider-add-cancel",
                            n_clicks=0,
                            type="button",
                            className="mubsir-modal-cancel-btn",
                        ),
                        html.Button(
                            "Add Insider",
                            id="insider-add-submit",
                            n_clicks=0,
                            type="button",
                            className="mubsir-modal-confirm-btn",
                        ),
                    ],
                    className="mubsir-modal-actions",
                ),
            ],
            className="mubsir-modal insider-add-dialog",
            role="dialog",
            **{"aria-modal": "true", "aria-labelledby": "insider-add-title"},
        ),
        id="insider-add-modal",
        className="mubsir-modal-overlay",
    )


# --------------------------------------------------------------------------
# PAGE
# --------------------------------------------------------------------------

def insider_management_page():
    """
    Page structure. Records are loaded by one callback when the page mounts
    (LIMIT INITIAL_LIMIT), so the loading indicator is visible meanwhile.
    """
    message, message_class = "", "insider-action-message"
    try:
        departments = get_departments()
    except Exception as exc:
        departments = []
        message = f"Departments could not be loaded. {error_message(exc)}"
        message_class = "insider-action-message error"

    return html.Div(
        [
            html.Div(
                [
                    html.Div(
                        [
                            html.H1("Insider Management", className="page-title"),
                            html.P(
                                "Manage employee profiles and monitoring access.",
                                className="muted",
                            ),
                        ]
                    ),
                    html.Button(
                        "Add Insider",
                        id="insider-add-open",
                        n_clicks=0,
                        type="button",
                        className="primary-btn insider-add-btn",
                    ),
                ],
                className="insider-page-header",
            ),

            html.Div(
                message,
                id="insider-page-message",
                className=message_class,
                role="alert",
            ),
            html.Div(
                "",
                id="insider-action-message",
                className="insider-action-message",
                role="status",
                **{"aria-live": "polite"},
            ),

            _filter_section(departments),
            _directory_section(),

            confirmation_modal("insider"),
            _add_insider_modal(departments),

            dcc.Store(id="insider-applied-filters", data={}),
            dcc.Store(id="insider-pending-action", data=None),
        ],
        className="admin-page insider-management-page",
    )
