"""Prepares the System Overview. No SQL and no components here."""

from pages.admin.overview import overview_data_access as data


def get_admin_summary():
    return data.load_counts()


def get_recent_alert_records():
    recent = data.load_recent_alerts()
    recent["timestamp"] = recent["timestamp"].astype(str)
    recent["risk_score"] = recent["risk_score"].round(2)
    recent["reviewed_by"] = recent["reviewed_by"].fillna("")
    return recent.to_dict("records")


def get_alerts_per_week():
    return data.load_alerts_per_week()
