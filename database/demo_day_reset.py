"""Puts the alerts of the demo day back to New, so Run Today can compute the day again.

The MUBSIR API refuses Run Today while the demo day has alerts under or after review (SR-10: a review is never lost
without notice). The dashboard first shows the analyst which alerts would lose their review; only after the analyst
confirms does reset_day(), in ONE transaction, run the database function mubsir_reset_demo_day (it deletes the reviews
of that day's alerts and sets the alerts back to 'open') and write the audit record: all are saved, or none.

The dashboard's database role may not delete reviews itself: it may only execute that function, which refuses every
day but the demo day (deliverables/demo_prep/create_reset_demo_day_function.sql). Other days are never touched.
"""
from sqlalchemy import text

from database.data_access import engine

# Alerts of one activity day that are not New any more, or that have a review row.
_REVIEWED_OF_DAY = """
    SELECT a.alert_ref
    FROM mubsir_alerts a
    JOIN model_prediction_outputs p ON p.prediction_id = a.prediction_id
    JOIN behavior_features f ON f.feature_id = p.feature_id
    WHERE f.evaluation_date = :day
      AND (a.alert_status <> 'open' OR EXISTS (SELECT 1 FROM alert_reviews r WHERE r.alert_id = a.alert_ref))
    ORDER BY a.alert_ref"""


def reviewed_alerts(day):
    """References of the alerts of `day` (a date) that are under or after review."""
    with engine.connect() as conn:
        return list(conn.execute(text(_REVIEWED_OF_DAY), {"day": day}).scalars())


def reset_day(day, audit):
    """Put the reviewed alerts of `day` back to New. audit(conn, refs) records it in the same transaction.

    Returns the references that were reset (empty when there was nothing to reset). Raises SQLAlchemyError when the
    database refuses (for example a day that is not the demo day); nothing is changed then.
    """
    with engine.begin() as conn:
        refs = list(conn.execute(text("SELECT * FROM mubsir_reset_demo_day(:day)"), {"day": day}).scalars())
        if refs:
            audit(conn, refs)
    return refs
