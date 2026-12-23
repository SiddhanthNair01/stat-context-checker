"""Images: read a chart or a screenshot with Gemini vision, then check charts for visual tricks."""
import re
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
    y_axis_min: Optional[float]      # lowest number printed on the VALUE axis
    y_axis_max: Optional[float]
    y_ticks: list[float]             # every number printed on the value axis, in order
    x_ticks: list[str]               # every label printed along the category/time axis, in order
    dual_axis: bool                  # two different value axes
    is_3d: bool
    uneven_x_intervals: bool         # Gemini's own guess (not used for flags: see ticks_uneven)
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
3. chart: only if there is a chart. Report only what is printed on it.
   - chart_type: one word: "bar" (any vertical, horizontal or column bars), "line", "pie" or "other".
   - The VALUE axis is the one with the measured numbers (vertical for column charts and line
     charts, HORIZONTAL for horizontal bar charts). y_axis_min / y_axis_max / y_ticks refer to it.
   - y_ticks: every number printed on the value axis, in order. x_ticks: every label printed
     along the other axis, in order, exactly as written.
   - points: one per bar or labelled point. If a value has no label, estimate it from the axis
     (one decimal place).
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
    if response.parsed is None:
        raise ValueError("Couldn't read this image (the AI returned no structured answer). Try another image.")
    return response.parsed


def is_bar(r: ChartReading) -> bool:
    """'bar', 'horizontal bar', 'column', 'stacked bar'... all count as bar charts."""
    return bool(re.search(r"bar|column", r.chart_type or "", re.I))


def is_line(r: ChartReading) -> bool:
    return bool(re.search(r"line|area", r.chart_type or "", re.I))


def lie_factor(r: ChartReading) -> Optional[float]:
    """Tufte's lie factor for bar charts: the change as drawn / the real change. 1.0 = honest."""
    if not is_bar(r) or len(r.points) < 2 or r.y_axis_min in (None, 0):
        return None
    lo, hi = min(p.value for p in r.points), max(p.value for p in r.points)
    if lo <= r.y_axis_min or lo <= 0:
        return None
    drawn = (hi - r.y_axis_min) / (lo - r.y_axis_min)   # bar heights as drawn
    real = hi / lo                                     # true ratio of the values
    return round(drawn / real, 2)


def _numbers(labels) -> list[float]:
    """Labels that are plain numbers or years ('2004', '15%') -> floats; others are skipped."""
    out = []
    for lab in labels:
        m = re.fullmatch(r"\s*-?\d+(?:\.\d+)?\s*%?\s*", str(lab).replace(",", ""))
        if m:
            out.append(float(re.sub(r"[%\s]", "", str(lab).replace(",", ""))))
    return out


def ticks_uneven(values) -> bool:
    """True if at least 3 numeric ticks are spaced unequally (e.g. 2004, 2014, 2020, 2022)."""
    nums = _numbers(values)
    if len(nums) < 3 or len(nums) < len(values) * 0.8:
        return False  # too few numbers, or mostly text labels: can't judge
    gaps = [b - a for a, b in zip(nums, nums[1:])]
    if not all(g > 0 for g in gaps) and not all(g < 0 for g in gaps):
        return False  # not in order: probably not a scale
    first = abs(gaps[0])
    return any(abs(abs(g) - first) > 0.02 * first for g in gaps)


def chart_flags(r: ChartReading) -> list[dict]:
    flags = []
    lf = lie_factor(r)
    if lf and lf > 1.5:
        flags.append({"code": "truncated_axis",
                      "message": f"The value axis starts at {r.y_axis_min:g}, not 0: the bars exaggerate the difference about {lf}x.",
                      "question": "How big is the difference if the bars start at zero?"})
    elif is_bar(r) and r.y_axis_min not in (None, 0) and r.y_axis_min > 0 and lf is None:
        flags.append({"code": "truncated_axis",
                      "message": f"The bars start at {r.y_axis_min:g}, not 0, which exaggerates the differences between them.",
                      "question": "How big is the difference if the bars start at zero?"})
    if is_line(r) and r.y_axis_min not in (None, 0) and r.y_axis_min > 0:
        flags.append({"code": "line_axis_nonzero",
                      "message": f"The axis starts at {r.y_axis_min:g}, not 0. That's normal for showing change over time, but it makes changes look bigger.",
                      "question": "How big is the change relative to the total?"})
    if r.dual_axis:
        flags.append({"code": "dual_axis",
                      "message": "Two different value axes: where the lines cross can be set by whoever made the chart.",
                      "question": "Would the two series look related on a single scale?"})
    if r.is_3d:
        flags.append({"code": "3d_effect",
                      "message": "A 3D effect distorts the size of slices or bars.",
                      "question": "What are the actual values behind each part?"})
    if ticks_uneven(r.x_ticks) or ticks_uneven(r.y_ticks):
        flags.append({"code": "uneven_x",
                      "message": "The axis labels are unevenly spaced (e.g. 2004, 2014, 2020 drawn as equal steps), which distorts the trend.",
                      "question": "What happened in the gaps that are skipped?"})
    if not r.source_note:
        flags.append({"code": "no_chart_source",
                      "message": "No data source is printed on the chart.",
                      "question": "Who produced these numbers?"})
    return flags
