"""Results that change only when the model scores again.

A result is kept until the scoring version changes: the number of model results and the time of the latest one.
Run Today (new results) and the demo-day reset (deleted results) both change it, so a page never shows a result
older than the database. Alert statuses change without scoring, so nothing that reads them is cached here.

The version itself is read at most once every VERSION_CHECK_SECONDS, so one page visit costs one small query.
"""
import threading
import time

from sqlalchemy import text

from database.data_access import autocommit_engine

VERSION_CHECK_SECONDS = 5
_MAX_ENTRIES = 500

_lock = threading.Lock()
_state = {"version": None, "checked_at": 0.0, "values": {}}


def _read_version():
    with autocommit_engine.connect() as conn:
        n, last = conn.execute(text("SELECT count(*), max(scored_at) FROM model_prediction_outputs")).one()
    return int(n), last


def scoring_version():
    """(number of model results, time of the latest one), re-read at most every VERSION_CHECK_SECONDS."""
    now = time.monotonic()
    with _lock:
        if _state["version"] is not None and now - _state["checked_at"] < VERSION_CHECK_SECONDS:
            return _state["version"]
    version = _read_version()
    with _lock:
        if version != _state["version"]:
            _state["values"] = {}          # new scoring: every kept result is out of date
        _state["version"], _state["checked_at"] = version, now
    return version


def _copy(value):
    """A copy the caller may change without changing the kept result (DataFrames, also inside a tuple)."""
    if isinstance(value, tuple):
        return tuple(_copy(v) for v in value)
    return value.copy() if hasattr(value, "copy") else value


def cached(name, key, compute):
    """compute() once per (name, key) and scoring version; returns a copy. `key` must be hashable."""
    version = scoring_version()
    with _lock:
        values = _state["values"]
        if (name, key) in values:
            return _copy(values[(name, key)])
    value = compute()
    with _lock:
        if _state["version"] == version:
            if len(_state["values"]) >= _MAX_ENTRIES:
                _state["values"] = {}
            _state["values"][(name, key)] = value
    return _copy(value)
