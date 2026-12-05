"""Plain security language for the analyst pages. Internal names of the detection system never reach the interface:
they are translated here, in one place. Nothing is calculated here."""
import pandas as pd

from database.mubsir_evidence import CRITICAL, HIGH, SUSPICIOUS, family_of, main_channels, split_feature

CHANNEL_ITEMS = {"Email": ("external e-mail", "external e-mails"), "USB": ("file copied to USB", "files copied to USB"),
                 "Web": ("web upload", "web uploads")}
ASK = {"Email": "the e-mail gateway for recipients and attachments", "USB": "the device records for the copied files",
       "Web": "the web proxy for the upload destinations"}
PRIORITY_TEXT = {"Critical": "Investigate first", "High": "Investigate next"}
STATUS_TEXT = {"New": "New", "Under Review": "Under Review", "Reviewed": "Reviewed"}


def plural(n, one, many=None):
    return f"{n} {one if n == 1 else (many or one + 's')}"


def items(channel, n):
    return plural(int(n), *CHANNEL_ITEMS[channel])


def title(channel):
    """'External e-mails', 'Files copied to USB', 'Web uploads'."""
    words = CHANNEL_ITEMS[channel][1]
    return words[0].upper() + words[1:]


def points(score):
    """Risk score as shown, with one decimal (99.3): never 100.0, because it is never a certainty."""
    return f"{min(99.9, round(float(score), 1)):.1f}"


def join(words):
    words = list(words)
    return "" if not words else (words[0] if len(words) == 1 else ", ".join(words[:-1]) + " and " + words[-1])


def level(score):
    return "High risk" if score > HIGH else ("Suspicious" if score > SUSPICIOUS else "Normal")


def tone(score):
    """The colour of a risk score."""
    return "critical" if score > CRITICAL else ("high" if score > HIGH else ("suspicious" if score > SUSPICIOUS else "normal"))


def period(window):
    return {5: "the last week", 10: "the last two weeks", 20: "the last four weeks", 30: "the last six weeks"}.get(
        window, f"the last {window} working days" if window else "today")


_VOLUME = {"email_event_count": ("E-mail activity", "e-mail actions"), "email_send_count": ("E-mail activity", "e-mails sent"),
           "email_view_count": ("E-mail activity", "e-mails opened"), "external_email_count": ("External e-mail", "external e-mails"),
           "internal_email_count": ("E-mail activity", "internal e-mails"), "file_event_count": ("File activity", "file actions"),
           "file_copy_count": ("File activity", "file copies"), "file_open_count": ("File activity", "files opened"),
           "file_write_count": ("File activity", "files saved"), "file_delete_count": ("File activity", "files deleted"),
           "usb_copy_count": ("USB copying", "files copied to USB"), "http_event_count": ("Web activity", "web actions"),
           "www_visit_count": ("Web activity", "web visits"), "www_download_count": ("Web activity", "downloads"),
           "www_upload_count": ("Web uploads", "web uploads"), "http_upload_count": ("Web uploads", "web uploads"),
           "unique_domains": ("Web activity", "different websites"), "logon_count": ("Logons", "logons"), "logoff_count": ("Logons", "logoffs")}
_CHANNEL = {"email": "External e-mail", "usb": "USB copying", "http": "Web uploads"}


def _channel_of(base):
    return next((w for k, w in _CHANNEL.items() if base.startswith((k, f"E_{k}"))), "Activity")


_ACTIVE_DAYS = ("email_active_days", "usb_active_days", "http_active_days")
_KIND_OF_BASE = {"multi_channel_days": "multi_days", "combined_channel_intensity": "combined",
                 "active_channel_count": "channel_count", **{base: "active_days" for base in _ACTIVE_DAYS}}


def reason_kind(feature, value):
    """What one stored reason measures: (kind, base, window, value). The wording functions only phrase it.

    kind is one of: run, build_up, together, moving, today, active_days, multi_days, combined, channel_count,
    active_today, volume.
    """
    base, window = split_feature(feature)
    value = None if value is None or pd.isna(value) else float(value)
    family = family_of(feature)
    if family == "accumulation":
        kind = "run" if base == "consecutive_elevated_days" else "build_up"
    elif family == "rotation":
        kind = "together" if base == "cross_channel_deviation_days" else "moving"
    elif family == "today":
        kind = "today"
    elif base in _KIND_OF_BASE:
        kind = _KIND_OF_BASE[base]
    elif base.endswith("_active_today"):
        kind = "active_today"
    else:
        kind = "volume"
    return kind, base, window, value


def today_is_unusual(base, value):
    """A "today" reason: above the employee's normal level (ratios count from 1)."""
    return value is not None and value > 0 and (not base.endswith("_ratio") or value > 1)


def reason(feature, value):
    """(title, detail) of one stored reason."""
    kind, base, w, v = reason_kind(feature, value)
    n, channel = int(v or 0), _channel_of(base)

    if kind == "volume":
        title, unit = _VOLUME.get(base, ("Activity", "actions"))
        count = f"{int(v):,} {unit}" if v is not None else unit
        heading = title if title == "Logons" else f"High {title[0].lower() + title[1:]}"
        return heading, f"{count} {'on this day' if not w else 'in ' + period(w)}"

    frequent = "Frequent web uploads" if base.startswith("http") else f"Frequent {channel.lower()}"
    normal = "Higher than this employee's normal level" if today_is_unusual(base, v) else "Within this employee's normal level"
    return {
        "run": ("Long run of unusual days", f"{plural(n, 'working day')} in a row above normal within {period(w)}"),
        "build_up": ("Unusual activity building up", f"Activity above normal added up over {period(w)}"),
        "together": ("Several channels unusual together", f"On {plural(n, 'day')} in {period(w)}"),
        "moving": ("Activity moving between channels", f"Over {period(w)}"),
        "today": (f"{channel} on this day", normal),
        "active_days": (frequent, f"Used on {n} of {w} working days"),
        "multi_days": ("Several channels used on the same day", f"On {n} of {w} working days"),
        "combined": ("Combined e-mail, USB and web use", f"Over {period(w)}"),
        "channel_count": ("Channels used on this day", plural(n, "channel")),
        "active_today": (f"{channel} on this day", "Used" if v else "Not used"),
    }[kind]


def reasons(top):
    """Stored reasons, strongest first: [{title, detail, family, raises, share (0-100), strength}]."""
    top = [t for t in top or [] if t.get("contribution") is not None]
    biggest = max((abs(t["contribution"]) for t in top), default=0) or 1.0
    out = []
    for t in top:
        title, detail = reason(t.get("feature"), t.get("value"))
        share = 100 * abs(t["contribution"]) / biggest
        out.append({"title": title, "detail": detail, "family": family_of(t.get("feature")), "raises": t["contribution"] > 0,
                    "share": share, "strength": "Strong" if share >= 60 else ("Moderate" if share >= 30 else "Slight"),
                    "effect": abs(t["contribution"])})
    return out


def main_indicators(top, limit=3):
    """The reasons that raise the score, with the same signal over different periods counted once."""
    out = {}
    for r in reasons(top):
        if r["raises"]:
            key = r["family"] if r["family"] in ("accumulation", "rotation") else r["title"]
            if key in out:
                out[key]["effect"] += r["effect"]
            else:
                out[key] = dict(r)
    rows = sorted(out.values(), key=lambda r: -r["effect"])[:limit]
    biggest = rows[0]["effect"] if rows else 1.0
    for r in rows:
        r["share"] = 100 * r["effect"] / biggest
        r["strength"] = "Strong" if r["share"] >= 60 else ("Moderate" if r["share"] >= 30 else "Slight")
    return rows


def short_reason(top):
    rows = main_indicators(top, 1)
    return rows[0]["title"] if rows else "No main reason stored"


def finding(led, shares, clearly_unusual=False):
    """(headline, sentence) of an alert. A suspicion, never a confirmed incident."""
    main = main_channels(shares)
    if led in ("accumulation", "use", "rotation", "today") and main:
        how = {"accumulation": "Unusual activity built up on", "use": "Unusually frequent use of",
               "rotation": "Unusual activity moved between", "today": "Unusually high activity on"}[led]
        return "Potential data exfiltration", f"{how} {join(main)}."
    if led == "volume" and clearly_unusual and main:
        return "Potential data exfiltration", f"Much more activity than usual, with unusual activity on {join(main)}."
    if led == "volume":
        return "Unusual activity level", "Much more activity than usual. It may be normal for the job: check the workload first."
    return "Unusual behaviour", "The behaviour is unusual, but little extra data left through e-mail, USB or web."


def after_alert(since):
    """(words, tone) of the situation after the alert."""
    if since is None:
        return "No later activity", "none"
    r = since["risk"]
    return ("Still high risk", "bad") if r > HIGH else (("Still suspicious", "warn") if r > SUSPICIOUS else ("Back to normal", "ok"))
