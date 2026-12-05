"""Prepares one alert for the Alert Details view. No SQL and no components here."""
import pandas as pd

from database.behaviour_data_access import employee_days, normal_buildup
from database.mubsir_evidence import (CHANNELS, HIGH, SUSPICIOUS, WINDOW, clearly_unusual, leading_family, main_channels,
                                      row_shares, streak_above)
from input_validation import validate_alert_id
from pages.analyst.alerts.details.data_access import load_alert
from pages.analyst.wording import after_alert, finding, reasons


def get_alert(alert_id):
    if not alert_id or not validate_alert_id(str(alert_id)):
        return None
    return load_alert(str(alert_id))


def get_alert_view(alert):
    """Everything the view shows about the alert: what happened, how urgent it is and why it was flagged."""
    day = pd.Timestamp(alert["day"])
    days, limits = employee_days(alert["user_id"])
    upto, after = days[days["day"] <= day], days[days["day"] > day]
    window, normal = upto.tail(WINDOW), normal_buildup()
    shares, led = row_shares(window.iloc[-1]), leading_family(alert["reasons"])
    since = None if after.empty else {"risk": float(after["risk_score"].iloc[-1]), "day": after["day"].iloc[-1],
                                      "peak": float(after["risk_score"].max()), "high_days": int((after["risk_score"] > HIGH).sum())}
    channels = []
    for name, col, *_ in CHANNELS:
        counts = pd.to_numeric(window[col], errors="coerce").fillna(0).astype(int)
        usual, limit = limits[name]
        channels.append({"name": name, "total": int(counts.sum()), "highest": int(counts.max()), "usual": usual, "limit": limit,
                         "day": window.loc[counts.idxmax(), "day"], "days_used": int((counts > 0).sum()),
                         "days_above": int(window[f"above_{name}"].sum())})
    above = [c for c in channels if c["days_above"]]
    busiest = max(above, key=lambda c: c["highest"] / max(c["limit"], 1)) if above else None
    unusual = clearly_unusual(window, normal)
    headline, sentence = finding(led, shares, unusual)
    total = float(window["acc_total"].iloc[-1])
    return {
        "score": float(alert["risk_score"]), "day": day, "start": window["day"].iloc[0], "days": len(window),
        "headline": headline, "sentence": sentence, "channels": channels, "shares": shares, "main": main_channels(shares),
        "above_days": int(window["above_day"].sum()), "above_today": bool(window["above_day"].iloc[-1]), "busiest": busiest,
        "unusual": unusual, "streak": streak_above(upto["risk_score"], SUSPICIOUS),
        "since": since, "after": after_alert(since),
        "led": led, "reasons": reasons(alert["reasons"]),
        "buildup_ratio": total / normal if normal else None, "quiet_share": float(window["quiet_total"].iloc[-1]) / total if total else 0.0,
    }
