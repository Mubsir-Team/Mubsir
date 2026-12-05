"""
"Run Today" button for the analyst dashboard: asks the separately deployed MUBSIR API to re-compute the
demo day, then follows the run live:
    starting -> cleared/waiting (the day's results are gone; pages show the day without them)
             -> computing -> done (results stored, the new alert appears)   (or: error)

Configuration (read from the dashboard's .env, loaded by database.data_access), HTTPS only (database/mubsir_api.py):
    MUBSIR_API_URL=https://your-api-host:8000
    MUBSIR_API_KEY=<your-api-key>
    MUBSIR_API_CA=/absolute/path/to/mubsir_api_ca.crt
Only Security Analysts can start a run; every request is written to audit_logs.
Other callbacks refresh themselves by listening to Input("mubsir-run-phase", "data").

When the API refuses because the demo day has alerts under or after review (SR-10), the analyst is shown which alerts
would lose their review and asked to confirm. Only then are they put back to New (database/demo_day_reset.py, with
the audit record in the same transaction) and Run Today is sent again. The day is always the one the API names in
its answer at that moment, never a value sent back by the browser.
"""
import re
from datetime import date

import requests
from dash import Input, Output, State, dcc, html, no_update
from flask import session
from sqlalchemy.exc import SQLAlchemyError

from components.Confirmation_modal import confirmation_modal
from database.data_access import is_analyst
from database.demo_day_reset import reset_day, reviewed_alerts
from database.mubsir_api import InsecureApiConfig, api_get, api_post
from input_validation import validate_date
from pages.admin.audit_logs.audit_logs_service import log_action, log_unauthorized, safe_log_action

LABEL = {"starting": "Starting…", "cleared": "Day cleared: its results were removed.",
         "waiting": "Day cleared — waiting before the new computation…",
         "computing": "MUBSIR is computing the day for every employee…"}


MODAL_CLOSED, MODAL_OPEN = "mubsir-modal-overlay", "mubsir-modal-overlay is-open"
_DAY = re.compile(r"(\d{4}-\d{2}-\d{2}) has \d+ alert")


def _log(action, text, day=None):
    safe_log_action(user_id=session.get("user_id"), action=action, entity_id=day, description=text)


def _log_answer(resp):
    """Started (202) and refused (anything else) are two different events."""
    try:
        answer = resp.json()
    except ValueError:
        answer = None
    answer = answer if isinstance(answer, dict) else {}
    if resp.status_code == 202:
        _log("MUBSIR_RUN_TODAY_REQUESTED", "Run Today was started.", answer.get("date"))
        return
    reason = {403: "not allowed, or demo mode is off", 409: "already running, or the day has reviewed alerts"}
    _log("MUBSIR_RUN_TODAY_REFUSED",
         f"The detection service refused: {reason.get(resp.status_code, 'unexpected answer')} (code {resp.status_code}).")


def run_button_layout():
    return html.Div(
        [
            html.Button("▶ Run Today", id="mubsir-run-btn", n_clicks=0, className="primary-btn run-today-btn"),
            html.Div(id="mubsir-run-result", className="run-today-status"),
            dcc.Interval(id="mubsir-run-poll", interval=1000, disabled=True),
            dcc.Store(id="mubsir-run-phase"),
            confirmation_modal("mubsir-run"),
        ],
        className="run-today",
    )


def _send():
    """POST /demo/run-today: (answer, None), or (None, the error view) when the API was not reached."""
    try:
        return api_post("/demo/run-today"), None
    except InsecureApiConfig as e:
        _log("MUBSIR_RUN_TODAY_UNREACHABLE", "Not sent: the connection settings are not secure.")
        return None, (html.Span(f"Run Today blocked: {e}.", className="error"), True, False)
    except requests.exceptions.SSLError:
        _log("MUBSIR_RUN_TODAY_UNREACHABLE", "Not sent: the certificate of the detection service was not verified.")
        return None, (html.Span("MUBSIR API certificate could not be verified (TLS).", className="error"), True, False)
    except requests.RequestException as e:
        _log("MUBSIR_RUN_TODAY_UNREACHABLE", f"The detection service did not answer ({type(e).__name__}).")
        return None, (html.Span(f"MUBSIR API not reachable ({type(e).__name__}).", className="error"), True, False)


def _detail(resp):
    try:
        answer = resp.json()
    except ValueError:
        return ""
    return str(answer.get("detail", "")) if isinstance(answer, dict) else ""


def _reviewed_day(resp):
    """The demo day when the API refused because of reviewed alerts (SR-10), else None."""
    if resp.status_code != 409:
        return None
    found = _DAY.search(_detail(resp))
    return date.fromisoformat(found.group(1)) if found and validate_date(found.group(1)) else None


def _answer_view(resp):
    """(status, poll disabled, button disabled) for the API's answer to Run Today."""
    if resp.status_code == 409:
        detail = _detail(resp)
        if "review" in detail:                     # SR-10: the day has reviewed alerts, its results are kept
            return html.Span(f"Run Today refused: {detail}.", className="error"), True, False
        return html.Span("A run is already in progress."), False, True
    if resp.status_code == 403:
        detail = _detail(resp) if resp.headers.get("content-type", "").startswith("application/json") else ""
        msg = ("Run Today is disabled on the MUBSIR API (demo mode off)." if "disabled" in detail
               else f"Run Today refused: {detail or 'not allowed'}.")
        return html.Span(msg, className="error"), True, False
    if resp.status_code != 202:
        return html.Span(f"MUBSIR API error {resp.status_code}.", className="error"), True, False
    return html.Span(LABEL["starting"]), False, True


def _confirm_text(day, refs):
    return (f"{day:%d %b %Y} has {len(refs)} alert(s) under or after review: {', '.join(refs)}. "
            "Reset them to New and run the day again? Their reviews (analyst, assessment and note) will be deleted. "
            "Alerts of other days are not changed.")


def _done_view(st):
    s = st.get("summary", {})
    alerts = s.get("new_alerts", [])
    secs = st.get("seconds", {}).get("run")
    text = (f"Run Today ({st.get('date')}): {s.get('predictions', 0)} employees scored"
            + (f" in {secs:.0f} s" if secs else "")
            + f" — High risk {s.get('high', 0)}, Suspicious {s.get('medium', 0)}, {len(alerts)} new alert(s)")
    links = [dcc.Link(f"{a['user_id']} · {a['risk_score']:.1f}", href=f"/alerts?alert={a.get('alert_ref', '')}",
                      className="table-action") for a in alerts if a.get("alert_ref")]
    return html.Div([html.Span(text)] + ([html.Span(" · ")] + links if links else []))


def register_run_button_callbacks(app):
    @app.callback(Output("mubsir-run-result", "children", allow_duplicate=True),
                  Output("mubsir-run-poll", "disabled", allow_duplicate=True),
                  Output("mubsir-run-btn", "disabled", allow_duplicate=True),
                  Output("mubsir-run-modal", "className", allow_duplicate=True),
                  Output("mubsir-run-modal-title", "children"),
                  Output("mubsir-run-modal-message", "children"),
                  Output("mubsir-run-modal-confirm", "children"),
                  Input("mubsir-run-btn", "n_clicks"), prevent_initial_call=True)
    def _start(n_clicks):
        closed = (MODAL_CLOSED, no_update, no_update, no_update)
        if not n_clicks:
            return no_update, no_update, no_update, *closed
        if not is_analyst():
            log_unauthorized("/dashboard", "Tried to start Run Today.")
            return html.Span("Analyst privileges are required.", className="error"), True, False, *closed
        resp, error = _send()
        if error:
            return *error, *closed
        _log_answer(resp)
        day = _reviewed_day(resp)
        refs = reviewed_alerts(day) if day else []
        if refs:                                   # SR-10: ask before any review is deleted
            return (html.Span("Waiting for your confirmation…"), True, False,
                    MODAL_OPEN, "Reset the demo day?", _confirm_text(day, refs), "Reset and run")
        return *_answer_view(resp), *closed

    @app.callback(Output("mubsir-run-modal", "className", allow_duplicate=True),
                  Output("mubsir-run-result", "children", allow_duplicate=True),
                  Input("mubsir-run-modal-cancel", "n_clicks"), prevent_initial_call=True)
    def _cancel(n_clicks):
        if not n_clicks:
            return no_update, no_update
        return MODAL_CLOSED, html.Span("Run Today cancelled: nothing was changed.")

    @app.callback(Output("mubsir-run-modal", "className", allow_duplicate=True),
                  Output("mubsir-run-result", "children", allow_duplicate=True),
                  Output("mubsir-run-poll", "disabled", allow_duplicate=True),
                  Output("mubsir-run-btn", "disabled", allow_duplicate=True),
                  Input("mubsir-run-modal-confirm", "n_clicks"), prevent_initial_call=True,
                  running=[(Output("mubsir-run-modal-confirm", "disabled"), True, False),
                           (Output("mubsir-run-modal-cancel", "disabled"), True, False)])
    def _reset_and_run(n_clicks):
        if not n_clicks:
            return no_update, no_update, no_update, no_update
        if not is_analyst():
            log_unauthorized("/dashboard", "Tried to reset the demo day.")
            return MODAL_CLOSED, html.Span("Analyst privileges are required.", className="error"), True, False
        # Ask the API again: the day to reset is the one it names now, not a value kept in the browser.
        resp, error = _send()
        if error:
            return MODAL_CLOSED, *error
        day = _reviewed_day(resp)
        if day is None:                            # nothing to reset any more: the answer itself is shown
            _log_answer(resp)
            return MODAL_CLOSED, *_answer_view(resp)

        user_id = session.get("user_id")

        def audit(conn, refs):
            log_action(user_id=user_id, action="MUBSIR_DEMO_DAY_RESET", entity_id=day.isoformat(), conn=conn,
                       description=f"Put back to New before Run Today, reviews deleted: {', '.join(refs)}.")

        try:
            refs = reset_day(day, audit)
        except SQLAlchemyError as e:
            _log("MUBSIR_DEMO_DAY_RESET_FAILED", f"The database refused the reset ({type(e).__name__}).", day.isoformat())
            return MODAL_CLOSED, html.Span("The demo day could not be reset: the database refused it. Nothing was "
                                           "changed.", className="error"), True, False
        resp, error = _send()
        if error:
            return MODAL_CLOSED, *error
        _log_answer(resp)
        view = _answer_view(resp)
        if resp.status_code == 202 and refs:
            view = (html.Span(f"{len(refs)} alert(s) put back to New. {LABEL['starting']}"), *view[1:])
        return MODAL_CLOSED, *view

    @app.callback(Output("mubsir-run-result", "children", allow_duplicate=True),
                  Output("mubsir-run-poll", "disabled", allow_duplicate=True),
                  Output("mubsir-run-btn", "disabled", allow_duplicate=True),
                  Output("mubsir-run-phase", "data"),
                  Input("mubsir-run-poll", "n_intervals"), State("mubsir-run-phase", "data"),
                  prevent_initial_call=True)
    def _poll(_, last):
        try:
            st = api_get("/demo/status").json()
        except (requests.RequestException, ValueError, InsecureApiConfig) as e:
            return html.Span(f"Lost contact with the MUBSIR API ({type(e).__name__}).", className="error"), True, False, no_update
        phase = st.get("phase", "idle")
        marker = {"phase": phase, "date": st.get("date"), "updated_at": st.get("updated_at")}
        changed = marker if (last or {}).get("updated_at") != marker["updated_at"] or (last or {}).get("phase") != phase \
            else no_update
        if phase == "done":
            return _done_view(st), True, False, changed
        if phase == "error":
            return html.Span(f"Run failed: {st.get('error')}", className="error"), True, False, changed
        return html.Span(LABEL.get(phase, phase)), False, True, changed
