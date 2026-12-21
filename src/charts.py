"""Images: read a chart or a screenshot with Gemini vision, then check charts for visual tricks."""
from typing import Optional

from google.genai import types
from pydantic import BaseModel

from src.llm import client, MODEL_ID


class Point(BaseModel):
    label: str
    value: float


class ChartReading(BaseModel):
    chart_type: str                  # "bar", "line", "pie" or "other"
    title: Optional[str]
    y_axis_min: Optional[float]      # lowest value printed on the y-axis
    y_axis_max: Optional[float]
    dual_axis: bool                  # two different y-axes
    is_3d: bool
    uneven_x_intervals: bool         # e.g. 2014, 2019, 2020, 2021 spaced evenly
    points: list[Point]
    source_note: Optional[str]       # data source printed on the chart


class ImageReading(BaseModel):
    kind: str                        # "chart", "text" (screenshot of an article/post), "both" or "other"
    text: str                        # all readable text in the image, in reading order
    chart: Optional[ChartReading]    # filled only if the image contains a chart


PROMPT = """You are reading an image a user uploaded to a fact-checking app.
1. kind: "chart" if it is mainly a chart, "text" if it is a screenshot of an article,
   post or message, "both" if it has a chart and substantial text, otherwise "other".
2. text: copy ALL readable text exactly as written, in reading order (headlines, captions,
   axis labels, source lines). Do not summarise or correct it.
3. chart: only if there is a chart. Report only what is printed on it. For y_axis_min and
   y_axis_max use the lowest and highest numbers printed on the y-axis. If a bar or point
   has no value label, estimate it from the axis (one decimal place).
Never add information that is not in the image."""


def guess_mime(filename: str) -> str:
    name = filename.lower()
    if name.endswith((".jpg", ".jpeg")):
        return "image/jpeg"
    if name.endswith(".webp"):
        return "image/webp"
    return "image/png"


def read_image(image_bytes: bytes, mime: str = "image/png") -> ImageReading:
    response = client.models.generate_content(
        model=MODEL_ID,
        contents=[types.Part.from_bytes(data=image_bytes, mime_type=mime), PROMPT],
        config={"response_mime_type": "application/json",
                "response_schema": ImageReading, "temperature": 0},
    )
    return response.parsed


def lie_factor(r: ChartReading) -> Optional[float]:
    """Tufte's lie factor for bar charts: the change as drawn / the real change. 1.0 = honest."""
    if r.chart_type != "bar" or len(r.points) < 2 or r.y_axis_min in (None, 0):
        return None
    lo, hi = min(p.value for p in r.points), max(p.value for p in r.points)
    if lo <= r.y_axis_min or lo <= 0:
        return None
    drawn = (hi - r.y_axis_min) / (lo - r.y_axis_min)   # bar heights as drawn
    real = hi / lo                                     # true ratio of the values
    return round(drawn / real, 2)


def chart_flags(r: ChartReading) -> list[dict]:
    flags = []
    lf = lie_factor(r)
    if lf and lf > 1.5:
        flags.append({"code": "truncated_axis",
                      "message": f"The y-axis starts at {r.y_axis_min:g}, not 0: the bars exaggerate the difference about {lf}x.",
                      "question": "How big is the difference if the bars start at zero?"})
    if r.dual_axis:
        flags.append({"code": "dual_axis",
                      "message": "Two different y-axes: where the lines cross can be set by whoever made the chart.",
                      "question": "Would the two lines look related on a single scale?"})
    if r.is_3d:
        flags.append({"code": "3d_effect",
                      "message": "A 3D effect distorts the size of slices or bars.",
                      "question": "What are the actual values behind each part?"})
    if r.uneven_x_intervals:
        flags.append({"code": "uneven_x",
                      "message": "Uneven time gaps on the x-axis make the trend look smoother or steeper than it is.",
                      "question": "What happened in the years that are skipped?"})
    if not r.source_note:
        flags.append({"code": "no_chart_source",
                      "message": "No data source is printed on the chart.",
                      "question": "Who produced these numbers?"})
    return flags