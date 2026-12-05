"""Risk score classification shared by User Investigation filters."""


def classify_risk_level(score):
    """Return the filter label for a model score; missing scores remain unclassified."""
    if score is None:
        return None

    value = float(score)
    if value > 85:
        return "High risk"
    if value > 60:
        return "Suspicious"
    return "Normal"


# The values of the Risk Level filter; anything else sent by the browser is refused.
RISK_LEVEL_FILTERS = ("All users", "High risk", "Normal", "Suspicious")
