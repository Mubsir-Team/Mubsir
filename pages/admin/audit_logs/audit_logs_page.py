import logging

from dash import dcc, html

from pages.admin.audit_logs.audit_logs_service import (
    PAGE_SIZE,
    get_audit_filter_options,
    get_audit_logs_page,
)


logger = logging.getLogger(__name__)

TABLE_HEADINGS = (
    "Log ID",
    "Time",
    "Who",
    "Category",
    "Activity",
    "Result",
    "Target",
    "Details",
    "IP address",
)


# --------------------------------------------------------------------------
# TABLE
# --------------------------------------------------------------------------

def category_badge(category, label):
    return html.Span(
        label,
        className=f"audit-category-badge audit-category-{category.lower().replace('_', '-')}",
    )


def result_badge(outcome, label):
    return html.Span(label, className=f"audit-result {outcome.lower()}")


def audit_table_rows(rows, empty_message="No audit records found."):
    if not rows:
        return [html.Div(empty_message, className="alert-empty-state")]

    table_rows = []
    for row in rows:
        user_title = (
            f"{row['who']} ({row['username']})"
            if row["username"] and row["username"] != row["who"]
            else row["who"]
        )
        table_rows.append(
            html.Div(
                [
                    html.Div(str(row["log_id"]), className="alert-cell audit-cell-id"),
                    html.Div(row["created_at"], className="alert-cell audit-cell-time"),
                    html.Div(
                        row["who"],
                        title=user_title,
                        className="alert-cell" if row["username"] else "alert-cell audit-cell-nobody",
                    ),
                    html.Div(
                        category_badge(row["category"], row["category_label"]),
                        className="alert-cell",
                    ),
                    html.Div(row["event_label"], className="alert-cell audit-cell-activity"),
                    html.Div(
                        result_badge(row["outcome"], row["outcome_label"]),
                        className="alert-cell",
                    ),
                    html.Div(row["target"], className="alert-cell"),
                    html.Div(
                        row["description"],
                        className="alert-cell audit-cell-description",
                    ),
                    html.Div(
                        row["ip_address"],
                        title=row["user_agent"] or None,
                        className="alert-cell audit-cell-mono",
                    ),
                ],
                className="alert-table-row",
            )
        )
    return table_rows


def records_summary(row_count, page_number, filtered):
    if row_count == 0:
        return (
            "No audit records match the selected filters."
            if filtered
            else "No audit records have been recorded yet."
        )

    first = (page_number - 1) * PAGE_SIZE + 1
    last = first + row_count - 1
    if row_count == 1 and page_number == 1:
        return "Showing 1 matching record." if filtered else "Showing 1 record."
    scope = "matching records" if filtered else "records"
    return f"Showing {scope} {first}–{last}, newest first."


# --------------------------------------------------------------------------
# FILTER FIELDS
# --------------------------------------------------------------------------

def _field(label, control, extra_class="", error_id=None):
    children = [html.Label(label, className="field-label"), control]
    if error_id:
        children.append(
            html.Div(
                "",
                id=error_id,
                className="audit-field-error",
                role="alert",
            )
        )
    return html.Div(
        children,
        className=f"audit-filter-field {extra_class}".strip(),
    )


def _dropdown(component_id, options, placeholder="All"):
    return dcc.Dropdown(
        id=component_id,
        options=options,
        multi=True,
        searchable=True,
        clearable=True,
        placeholder=placeholder,
    )


def _text_input(component_id, placeholder, max_length):
    return dcc.Input(
        id=component_id,
        type="text",
        placeholder=placeholder,
        maxLength=max_length,
        # The value is only read as State when a button is pressed, so typing
        # never sends a request to the server.
        debounce=False,
        className="audit-text-input",
    )


# --------------------------------------------------------------------------
# PAGE
# --------------------------------------------------------------------------

def audit_logs_page():
    options = get_audit_filter_options()

    # The first PAGE_SIZE records are fetched once, here, while the page is
    # rendered. The callback does not run on page load, so opening the page
    # costs exactly one small query.
    message = ""
    message_class = "audit-message"
    try:
        initial = get_audit_logs_page(filters={}, before_id=None)
    except Exception:
        logger.exception("Failed to load initial Audit Logs.")
        initial = {"rows": [], "has_more": False, "last_id": None}
        message = "Audit Logs could not be loaded. Please try again."
        message_class = "audit-message error"

    return html.Div(
        [
            html.Div(
                [
                    html.Div(
                        [
                            html.H1("Audit Logs", className="page-title"),
                            html.P(
                                "Who did what, to which target, and whether it succeeded.",
                                className="muted",
                            ),
                        ],
                    ),
                    html.Button(
                        "Refresh",
                        id="audit-refresh",
                        n_clicks=0,
                        type="button",
                        className="primary-btn audit-refresh-btn",
                    ),
                ],
                className="audit-page-header",
            ),

            html.Div(
                [
                    # ---------------- Filters ----------------
                    html.Div(
                        [
                            html.Div(
                                [
                                    html.Div(
                                        [
                                            html.H2("Search & Filters"),
                                            html.P(
                                                "Set filters and select Apply Filters. Only matching records are loaded.",
                                                className="muted",
                                            ),
                                        ],
                                        className="audit-section-heading",
                                    ),
                                    _field(
                                        "Date Range",
                                        dcc.DatePickerRange(
                                            id="audit-date-range",
                                            start_date_placeholder_text="Start date",
                                            end_date_placeholder_text="End date",
                                            display_format="YYYY-MM-DD",
                                            clearable=True,
                                            className="audit-date-range",
                                        ),
                                        "audit-date-field",
                                    ),
                                ],
                                className="audit-filters-top",
                            ),

                            html.Div(
                                [
                                    _field(
                                        "Search",
                                        _text_input(
                                            "audit-search",
                                            "Search who, target, activity, details, log ID or IP address...",
                                            100,
                                        ),
                                        "audit-filter-wide",
                                        error_id="audit-search-error",
                                    ),
                                    _field(
                                        "Category",
                                        _dropdown("audit-category-filter", options["categories"]),
                                    ),
                                    _field(
                                        "Activity",
                                        _dropdown("audit-activity-filter", options["activities"]),
                                    ),
                                    _field(
                                        "Result",
                                        _dropdown("audit-outcome-filter", options["outcomes"]),
                                    ),
                                    _field(
                                        "Who",
                                        _dropdown("audit-user-filter", options["users"]),
                                    ),
                                ],
                                className="audit-filters-grid",
                            ),

                            html.Div(
                                [
                                    html.Button(
                                        "Clear Filters",
                                        id="audit-clear-filters",
                                        n_clicks=0,
                                        type="button",
                                        className="audit-secondary-btn",
                                    ),
                                    html.Button(
                                        "Apply Filters",
                                        id="audit-apply-filters",
                                        n_clicks=0,
                                        type="button",
                                        className="primary-btn",
                                    ),
                                ],
                                className="audit-filter-actions",
                            ),
                        ],
                        className="audit-filters-section",
                    ),

                    # ---------------- Records ----------------
                    html.Div(
                        [
                            html.Div(
                                [
                                    html.H3("Recent Activity"),
                                    html.P(
                                        records_summary(len(initial["rows"]), 1, False),
                                        id="audit-logs-summary",
                                        className="muted",
                                    ),
                                ],
                                className="audit-records-heading",
                            ),

                            html.Div(
                                message,
                                id="audit-logs-message",
                                className=message_class,
                                role="status",
                                **{"aria-live": "polite"},
                            ),

                            html.Div(
                                html.Div(
                                    [
                                        html.Div(
                                            [
                                                html.Div(heading, className="alert-table-heading")
                                                for heading in TABLE_HEADINGS
                                            ],
                                            className="alert-table-header",
                                        ),
                                        html.Div(
                                            audit_table_rows(initial["rows"]),
                                            id="audit-logs-table-body",
                                            className="alert-table-body",
                                        ),
                                    ],
                                    id="audit-logs-table",
                                    className="alert-table audit-logs-table",
                                ),
                                className="audit-table-scroll",
                            ),

                            html.Div(
                                [
                                    html.Button(
                                        "← Newer",
                                        id="audit-newer-btn",
                                        n_clicks=0,
                                        type="button",
                                        disabled=True,
                                        className="audit-secondary-btn",
                                    ),
                                    html.Span(
                                        f"{PAGE_SIZE} records per page",
                                        className="muted audit-page-size",
                                    ),
                                    html.Button(
                                        "Older →",
                                        id="audit-older-btn",
                                        n_clicks=0,
                                        type="button",
                                        disabled=not initial["has_more"],
                                        className="audit-secondary-btn",
                                    ),
                                ],
                                className="audit-pager",
                            ),
                        ],
                        className="audit-table-section",
                    ),

                    dcc.Store(id="audit-logs-applied-filters", data={}),
                    dcc.Store(
                        id="audit-logs-cursor",
                        data={
                            "stack": [None],
                            "last_id": initial["last_id"],
                            "has_more": initial["has_more"],
                        },
                    ),
                ],
                className="panel audit-logs-panel",
            ),
        ],
        className="admin-page audit-logs-page",
    )
