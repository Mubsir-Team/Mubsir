"""Loads the slow part of the System Overview after the page is shown."""

from dash import Input, Output, no_update

from database.data_access import is_admin
from pages.admin.overview.overview_page import mubsir_section


def register_overview_callbacks(app):
    # Runs once, when the page is inserted. The service check may take seconds
    # and no longer delays the page itself.
    @app.callback(
        Output("overview-detection", "children"),
        Input("overview-detection", "id"),
    )
    def load_detection_section(_):
        return mubsir_section() if is_admin() else no_update
