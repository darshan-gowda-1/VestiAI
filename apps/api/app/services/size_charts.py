"""
VestiAI Garment Size Charts & Fit Statistics Service
Provides category- and silhouette-aware garment measurement tables (cm)
so fit guidance relies on structured garment dimensions alongside user feedback.
"""
from typing import Iterable


_UPPER_CHARTS: dict[str, dict[str, dict[str, float]]] = {
    "Tailored": {
        "XS": {"chest_cm": 92, "shoulder_cm": 42, "length_cm": 68},
        "S": {"chest_cm": 98, "shoulder_cm": 44, "length_cm": 70},
        "M": {"chest_cm": 104, "shoulder_cm": 46, "length_cm": 72},
        "L": {"chest_cm": 110, "shoulder_cm": 48, "length_cm": 74},
        "XL": {"chest_cm": 116, "shoulder_cm": 50, "length_cm": 76},
    },
    "Relaxed": {
        "XS": {"chest_cm": 98, "shoulder_cm": 44, "length_cm": 69},
        "S": {"chest_cm": 104, "shoulder_cm": 46, "length_cm": 71},
        "M": {"chest_cm": 110, "shoulder_cm": 48, "length_cm": 73},
        "L": {"chest_cm": 116, "shoulder_cm": 50, "length_cm": 75},
        "XL": {"chest_cm": 122, "shoulder_cm": 52, "length_cm": 77},
    },
    "Oversized": {
        "XS": {"chest_cm": 104, "shoulder_cm": 47, "length_cm": 71},
        "S": {"chest_cm": 110, "shoulder_cm": 49, "length_cm": 73},
        "M": {"chest_cm": 116, "shoulder_cm": 51, "length_cm": 75},
        "L": {"chest_cm": 122, "shoulder_cm": 53, "length_cm": 77},
        "XL": {"chest_cm": 128, "shoulder_cm": 55, "length_cm": 79},
    },
}

_LOWER_CHART: dict[str, dict[str, float]] = {
    "XS": {"waist_cm": 70, "hip_cm": 92, "length_cm": 98},
    "S": {"waist_cm": 75, "hip_cm": 97, "length_cm": 100},
    "M": {"waist_cm": 80, "hip_cm": 102, "length_cm": 102},
    "L": {"waist_cm": 86, "hip_cm": 108, "length_cm": 103},
    "XL": {"waist_cm": 92, "hip_cm": 114, "length_cm": 104},
}

_DRESS_CHART: dict[str, dict[str, float]] = {
    "XS": {"chest_cm": 84, "waist_cm": 66, "length_cm": 116},
    "S": {"chest_cm": 89, "waist_cm": 71, "length_cm": 118},
    "M": {"chest_cm": 94, "waist_cm": 76, "length_cm": 120},
    "L": {"chest_cm": 100, "waist_cm": 82, "length_cm": 122},
}


def build_size_chart(category_slug: str | None, fit_type: str, sizes: list[str]) -> list[dict[str, float | str]]:
    """Build structured garment measurement rows for available sizes."""
    cat = (category_slug or "jacket").lower()
    if cat in ("trousers", "skirt"):
        table = _LOWER_CHART
    elif cat == "dress":
        table = _DRESS_CHART
    else:
        table = _UPPER_CHARTS.get(fit_type, _UPPER_CHARTS["Tailored"])

    rows: list[dict[str, float | str]] = []
    for sz in sizes:
        metrics = table.get(sz) or table.get("M") or {}
        rows.append({"size": sz, **metrics})
    return rows


def summarize_fit_feedback(feedback_values: Iterable[str]) -> dict[str, int]:
    counts = {"Runs Small": 0, "True to Size": 0, "Runs Large": 0}
    for val in feedback_values:
        if val in counts:
            counts[val] += 1
    return counts
