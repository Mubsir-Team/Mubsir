"""
Evidence derived from MUBSIR's stored results. Pure calculations: no database, no model, no interface text.

Build-up = the model's cumulative_deviation_10wd: the sum, over the last 10 scored workdays and the three channels, of
E = max(0, count - P50) / max(1, P95 - P50)  (RULE_CUMULATIVE in mubsir/features.py). The same formula on the stored
daily counts and the stored 2010 baseline gives each channel's share of it. In the interface P50 is "normal" and P95 is
the "normal limit".
"""
import re

import pandas as pd

WINDOW = 10
SUSPICIOUS, HIGH, CRITICAL = 60.0, 85.0, 92.63        # frozen thresholds of the model
# channel, count column, baseline prefix, chart colour
CHANNELS = (("Email", "email_n", "email_count", "#087EAD"),
            ("USB", "usb_n", "usb_copy", "#D99025"),
            ("Web", "web_n", "http_upload", "#0D9F9A"))
CHANNEL_COLORS = {name: color for name, _, _, color in CHANNELS}
MAIN_SHARE = 15.0                                      # a channel below this share is not named in a sentence


# ----------------------------------------------------------------------------- activity above normal
def channel_baseline(baseline, prefix):
    """(normal, normal limit) of one channel, or (None, None) when the employee has no 2010 history on it."""
    p50, p95 = (baseline or {}).get(f"{prefix}_p50"), (baseline or {}).get(f"{prefix}_p95")
    return (None, None) if p50 is None or p95 is None else (float(p50), float(p95))


def add_accumulation(days, baseline):
    """Adds, per channel: ex_ (excess of the day), above_ (over the normal limit), acc_ (excess over the last 10 rows);
    and acc_total, quiet_total (the part built on channel-days within the limit), above_day.
    `days`: one row per scored workday of ONE employee, ordered by date."""
    d = days.copy()
    quiet = pd.Series(0.0, index=d.index)
    for name, col, prefix, _ in CHANNELS:
        p50, p95 = channel_baseline(baseline, prefix)
        count = pd.to_numeric(d[col], errors="coerce").fillna(0.0)
        usable = p50 is not None and p50 > 0 and p95 > 0 and p95 >= p50
        d[f"ex_{name}"] = (count - p50).clip(lower=0) / max(1.0, p95 - p50) if usable else 0.0
        d[f"above_{name}"] = count > p95 if p95 is not None else False
        d[f"acc_{name}"] = d[f"ex_{name}"].rolling(WINDOW, min_periods=1).sum()
        quiet = quiet + d[f"ex_{name}"].where(~d[f"above_{name}"], 0.0)
    d["acc_total"] = sum(d[f"acc_{name}"] for name, *_ in CHANNELS)
    d["quiet_total"] = quiet.rolling(WINDOW, min_periods=1).sum()
    d["above_day"] = d[[f"above_{name}" for name, *_ in CHANNELS]].any(axis=1)
    return d


def channel_shares(amounts):
    """{'Email': 5.3, ...} -> [('Email', 53.0), ...] in percent, largest first; [] when nothing is above normal."""
    clean = {k: float(v) for k, v in amounts.items() if v is not None and pd.notna(v)}
    total = sum(clean.values())
    if total <= 1e-9:
        return []
    return [(k, 100 * v / total) for k, v in sorted(clean.items(), key=lambda kv: -kv[1]) if v > 1e-9]


def row_shares(row):
    return channel_shares({name: row[f"acc_{name}"] for name, *_ in CHANNELS})


def main_channels(shares):
    return [name for name, pct in shares if pct >= MAIN_SHARE]


def streak_above(risks, threshold):
    """Scored workdays in a row above `threshold`, counted back from the last one."""
    n = 0
    for r in reversed(list(risks)):
        if not r > threshold:
            break
        n += 1
    return n


def channel_order(days):
    """The leading channel (largest excess) of each day that has an excess, without immediate repetitions."""
    order = []
    for _, r in days.iterrows():
        name, value = max(((n, r[f"ex_{n}"]) for n, *_ in CHANNELS), key=lambda x: x[1])
        if value > 0 and (not order or order[-1] != name):
            order.append(name)
    return order


def clearly_unusual(window, normal_buildup):
    """Above the normal limit on 2 or more days, or a build-up above the normal range. Only used to choose the wording."""
    return int(window["above_day"].sum()) >= 2 or (normal_buildup is not None and window["acc_total"].iloc[-1] > normal_buildup)


# ----------------------------------------------------------------------------- what a stored reason measures
_ROTATION = {"nr_m", "nr_entropy", "nr_excl_days", "nr_overlap_days", "nr_alt", "nr_handoff", "nr_gap_alt_2",
             "dominant_channel_switches", "channel_distribution_shift", "cross_channel_deviation_days"}
_ACCUMULATION = {"cumulative_deviation", "consecutive_elevated_days", "nr_stealth_acc"}
_USE = {"email_active_days", "usb_active_days", "http_active_days", "email_active_today", "usb_active_today",
        "http_upload_active_today", "active_channel_count", "multi_channel_days", "combined_channel_intensity"}
_TODAY = {"email_count_above_p95", "usb_copy_above_p95", "http_upload_above_p95", "email_count_to_p95_ratio",
          "email_count_to_p90_ratio", "E_email_today", "E_usb_today", "E_http_today"}


def split_feature(feature):
    """('cumulative_deviation', 10) of 'cumulative_deviation_10wd'; the window is None when there is none."""
    m = re.fullmatch(r"(.+?)_(\d+)wd", feature or "")
    return (m.group(1), int(m.group(2))) if m else (feature or "", None)


def family_of(feature):
    base, window = split_feature(feature)
    if base in _ACCUMULATION:
        return "accumulation"
    if base in _ROTATION:
        return "rotation"
    if base in _TODAY:
        return "today"
    if base in _USE or window:       # *_count_5wd ...: totals of one channel over a window
        return "use"
    return "volume"                  # the 18 daily counts


def leading_family(top):
    """Family of the strongest stored reason that raises the score, or None."""
    raising = [t for t in top or [] if (t.get("contribution") or 0) > 0]
    return family_of(max(raising, key=lambda t: t["contribution"]).get("feature")) if raising else None
