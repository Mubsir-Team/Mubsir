
from dash import html


def confirmation_modal(prefix):
    return html.Div(
        id=f"{prefix}-modal",
        className="mubsir-modal-overlay",
        children=[
            html.Div(
                className="mubsir-modal",
                role="dialog",
                **{
                    "aria-modal": "true",
                    "aria-labelledby": f"{prefix}-modal-title",
                },
                children=[
                    html.Div(
                        className="mubsir-modal-icon",
                        children="!",
                    ),

                    html.H3(
                        "Confirm Action",
                        id=f"{prefix}-modal-title",
                        className="mubsir-modal-title",
                    ),

                    html.P(
                        "",
                        id=f"{prefix}-modal-message",
                        className="mubsir-modal-message",
                    ),

                    html.Div(
                        [
                            html.Button(
                                "Cancel",
                                id=f"{prefix}-modal-cancel",
                                n_clicks=0,
                                className="mubsir-modal-cancel-btn",
                            ),

                            html.Button(
                                "Confirm",
                                id=f"{prefix}-modal-confirm",
                                n_clicks=0,
                                className="mubsir-modal-confirm-btn",
                            ),
                        ],
                        className="mubsir-modal-actions",
                    ),
                ],
            ),
        ],
    )
