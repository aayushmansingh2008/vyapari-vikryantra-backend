from copy import deepcopy
from threading import Lock
from typing import Literal

import plotly.graph_objects as go

from app.visualization.schemas import ChartResponse


_RENDER_LOCK = Lock()


def render_chart(
    chart: ChartResponse,
    image_format: Literal["png", "pdf"] = "png",
) -> bytes:

    if image_format not in ("png", "pdf"):
        raise ValueError("Unsupported chart format")

    figure = go.Figure(
        data=deepcopy(chart.data),
        layout=deepcopy(chart.layout),
    )

    figure.update_layout(
        autosize=False,
        width=1100,
        height=650,
        paper_bgcolor="#FFFFFF",
        plot_bgcolor="#FFFFFF",
    )

    with _RENDER_LOCK:

        return figure.to_image(
            format=image_format,
            width=1100,
            height=650,
            scale=2 if image_format == "png" else 1,
        )