"""Build the progress page: one self-contained HTML file from the `output` CSV.

The page opens on the latest session and then shows long-term trends. All
numbers come from tools/logbook_stats.py, the same module analysis.ipynb uses.

    .venv/bin/python tools/build_page.py            # output -> site/index.html

The page embeds the whole logbook, which is why site/ is gitignored.
"""
import argparse
import datetime as dt
import json
import math
import os
import sys

import pandas as pd

# Run as a script, `tools` is not on the path; as `tools.build_page` it is.
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from tools import logbook_stats as ls

PLACEHOLDER = "/*__PAYLOAD__*/null"
TEMPLATE_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "page_template.html")


def _clean(obj):
    """Make pandas/numpy values JSON-safe: NaN -> None, dates -> ISO strings."""
    if isinstance(obj, dict):
        return {str(k): _clean(v) for k, v in obj.items()}
    if isinstance(obj, (list, tuple)):
        return [_clean(v) for v in obj]
    if isinstance(obj, (pd.Timestamp, dt.datetime, dt.date)):
        return obj.isoformat()
    if isinstance(obj, pd.Period):
        return str(obj)
    if hasattr(obj, "item") and not isinstance(obj, (str, bytes)):
        obj = obj.item()
    if isinstance(obj, float) and math.isnan(obj):
        return None
    if obj is pd.NaT:
        return None
    return obj


def _charts(df, day):
    sent = df[df["is_ascent"].astype(bool)]

    per_session = sent.dropna(subset=["font_rank"]).groupby("session_date")["font_rank"]
    grade_progression = [
        {"date": d, "max": row["max"], "mean": row["mean"], "latest": d == day}
        for d, row in per_session.agg(["max", "mean"]).iterrows()
    ]

    top10 = ls.monthly_top10(df)
    pivot = ls.monthly_points_by_grade(top10)
    months = [m.strftime("%Y-%m") for m in pivot.index]
    monthly_points = {
        "months": months,
        "latest_month": pd.Period(day, freq="M").strftime("%Y-%m"),
        # The page colours grades on a ramp across this list, so a forker who
        # adds 7A to GRADE_ORDER gets a distinct colour for it.
        "grade_order": ls.GRADE_ORDER,
        "series": [
            {"grade": g, "color": ls.GRADE_COLORS[g], "values": list(pivot[g])}
            for g in ls.GRADE_ORDER
            if pivot[g].sum() > 0
        ],
    }

    milestones = ls.benchmark_milestones(df)
    milestones_payload = {
        "start": df["date"].min(),
        "steps": milestones.to_dict("records"),
        "latest": [
            m["grade"] for m in milestones.to_dict("records")
            if (m["date"] - ls.SESSION_DAY_OFFSET).date() == day
        ],
    }

    send_rate = ls.grade_stats(df).assign(font_grade=lambda s: s["font_grade"].astype(str))

    per_day = df.groupby("session_date").size()
    month_of = pd.to_datetime(df["session_date"]).dt.to_period("M")
    sessions_per_month = df.groupby(month_of)["session_date"].nunique()
    sessions = {
        "per_session": [
            {"date": d, "logs": n, "latest": d == day} for d, n in per_day.items()
        ],
        "per_month": [
            {"month": m.strftime("%Y-%m"), "sessions": n}
            for m, n in sessions_per_month.items()
        ],
    }

    capped = df["tries"].clip(upper=15).value_counts().reindex(range(1, 16), fill_value=0)
    avg_tries = df.groupby("font_grade", observed=True)["tries"].mean()
    tries = {
        "distribution": [{"tries": t, "count": c} for t, c in capped.items()],
        "by_grade": [{"grade": str(g), "avg": v} for g, v in avg_tries.items()],
    }

    angle_stats = df.groupby("angle").agg(
        logs=("climb_name", "count"),
        ascents=("is_ascent", "sum"),
        avg_rank=("font_rank", "mean"),
        max_rank=("font_rank", "max"),
    ).reset_index()
    angle_stats["send_rate"] = angle_stats["ascents"] / angle_stats["logs"]

    routes = df.groupby("climb_name").agg(
        sessions=("session_date", "nunique"),
        logs=("climb_name", "count"),
        grade=("font_grade", "first"),
        ascents=("is_ascent", "sum"),
    ).sort_values(["sessions", "logs"], ascending=False).head(15).reset_index()
    routes["grade"] = routes["grade"].astype(str).replace("nan", None)
    today_names = set(df.loc[df["session_date"] == day, "climb_name"])
    routes["latest"] = routes["climb_name"].isin(today_names)

    return {
        "font_order": ls.FONT_ORDER,
        "grade_progression": grade_progression,
        "monthly_points": monthly_points,
        "milestones": milestones_payload,
        "send_rate": send_rate.to_dict("records"),
        "sessions_per_month": sessions,
        "tries": tries,
        "angles": angle_stats.to_dict("records"),
        "top_routes": routes.to_dict("records"),
    }


def build_payload(df):
    """Everything the page shows, as plain JSON-ready data."""
    day = ls.latest_session(df)
    return _clean({
        "generated_at": dt.datetime.now().astimezone().isoformat(timespec="minutes"),
        "recap": ls.session_recap(df, day),
        "climbs": ls.session_climbs(df, day),
        "bests": ls.personal_bests(df, day),
        "summary": ls.summary(df),
        "charts": _charts(df, day),
    })


def render(payload, template):
    """Put the payload into the template's single placeholder.

    Every "<" is escaped, so a climb named "</script>" can't end the script tag.
    """
    if PLACEHOLDER not in template:
        raise ValueError(f"template has no {PLACEHOLDER} placeholder")
    data = json.dumps(payload, ensure_ascii=False).replace("<", "\\u003c")
    return template.replace(PLACEHOLDER, data, 1)


def main():
    p = argparse.ArgumentParser(description=__doc__,
                                formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("-i", "--input", default="output")
    p.add_argument("-o", "--output", default=os.path.join("site", "index.html"))
    args = p.parse_args()

    with open(TEMPLATE_PATH, encoding="utf-8") as f:
        template = f.read()
    html = render(build_payload(ls.load_logbook(args.input)), template)
    os.makedirs(os.path.dirname(args.output) or ".", exist_ok=True)
    with open(args.output, "w", encoding="utf-8") as f:
        f.write(html)
    print(f"wrote {args.output}")


if __name__ == "__main__":
    main()
