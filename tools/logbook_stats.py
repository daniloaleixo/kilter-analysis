"""Shared logbook numbers for analysis.ipynb and the progress page.

Both read the `output` CSV through this module, so grades, flashes, points and
benchmarks are defined once and the two can never disagree. Change a definition
here, not in the notebook.
"""
import numpy as np
import pandas as pd

# Font grades, ordered easiest -> hardest. Making this a Categorical means
# groupby and sort_index follow difficulty rather than alphabetical order
# ("6A+" would otherwise sort before "6B", but "6C" before "6a").
FONT_ORDER = ["4A", "4B", "4C", "5A", "5B", "5C",
              "6A", "6A+", "6B", "6B+", "6C", "6C+",
              "7A", "7A+", "7B", "7B+", "7C", "7C+", "8A"]

# The exporter writes UTC. Shifting back 6 hours puts evening sessions in the
# Americas (logged after midnight UTC) on the right day, and leaves daytime
# sessions in Europe on theirs, without needing to know where you were.
SESSION_DAY_OFFSET = pd.Timedelta(hours=6)


def parse_font_grade(grade_str):
    """Extract the Font grade from strings like '5c/V2', '6a+/V3'."""
    if grade_str is None or (isinstance(grade_str, float) and np.isnan(grade_str)):
        return np.nan
    return str(grade_str).split("/")[0].strip().upper()


def font_label(rank):
    """Turn a numeric rank back into its Font grade, for axis ticks."""
    return FONT_ORDER[round(float(rank))] if pd.notna(rank) else ""


def prepare(df):
    """Add the derived columns every analysis uses.

    font_grade  ordered Categorical over FONT_ORDER
    font_rank   position on the Font scale (NaN where the grade is missing)
    session_date  the climbing day, see SESSION_DAY_OFFSET
    is_flash    the climb's first log of the session is a send in one try
    """
    df = df.copy()
    df["date"] = pd.to_datetime(df["date"])
    df = df.sort_values("date", kind="stable").reset_index(drop=True)

    df["font_grade"] = pd.Categorical(
        df["displayed_grade"].apply(parse_font_grade),
        categories=FONT_ORDER,
        ordered=True,
    )
    # Averages and trend lines need a number, and codes is -1 wherever the
    # grade is missing, so blank those out.
    codes = df["font_grade"].cat.codes
    df["font_rank"] = codes.where(codes >= 0).astype(float)

    df["session_date"] = (df["date"] - SESSION_DAY_OFFSET).dt.date

    # A 1-try send after a failed attempt the same day is not a flash, so only
    # the climb's first log of the session can be one.
    first = ~df.duplicated(["session_date", "climb_name", "angle"], keep="first")
    df["is_flash"] = first & df["is_ascent"].astype(bool) & (df["tries"] == 1)
    return df


def load_logbook(path="output"):
    return prepare(pd.read_csv(path, parse_dates=["date"]))


def grade_stats(df):
    """Logs, sends, flashes and their rates per grade."""
    stats = df.groupby("font_grade", observed=True).agg(
        total=pd.NamedAgg(column="is_ascent", aggfunc="count"),
        ascents=pd.NamedAgg(column="is_ascent", aggfunc="sum"),
        flashes=pd.NamedAgg(column="is_flash", aggfunc="sum"),
    ).reset_index()
    stats["ascents"] = stats["ascents"].astype(int)
    stats["flashes"] = stats["flashes"].astype(int)
    stats["send_rate"] = stats["ascents"] / stats["total"]
    stats["flash_rate"] = stats["flashes"] / stats["total"]
    return stats


def summary(df):
    ascents = int(df["is_ascent"].sum())
    flashes = int(df["is_flash"].sum())
    logs = len(df)
    return {
        "sessions": int(df["session_date"].nunique()),
        "logs": logs,
        "ascents": ascents,
        "flashes": flashes,
        "unique_climbs": int(df["climb_name"].nunique()),
        "highest_grade": font_label(df.loc[df["is_ascent"].astype(bool), "font_rank"].max()),
        "send_rate": ascents / logs if logs else 0.0,
        "flash_rate": flashes / logs if logs else 0.0,
    }


# --- Monthly points ----------------------------------------------------------

# Tune these to your own grade range; grades not listed score 0. Add new
# grades to GRADE_ORDER and GRADE_COLORS too.
FONT_GRADE_POINTS = {
    "6C+": 75,
    "6C": 55,
    "6B+": 40,
    "6B": 30,
    "6A+": 22,
    "6A": 16,
}

GRADE_COLORS = {
    "6A": "#66c2a5",
    "6A+": "#fc8d62",
    "6B": "#8da0cb",
    "6B+": "#e78ac3",
    "6C": "#a6d854",
    "6C+": "#ffd92f",
}

# Ordered from easiest to hardest for stacking
GRADE_ORDER = ["6A", "6A+", "6B", "6B+", "6C", "6C+"]


def compute_points(row):
    # font_grade is NaN (a float) wherever displayed_grade was missing, so
    # guard before using it.
    font_grade = row["font_grade"]
    if not isinstance(font_grade, str):
        return 0.0
    base = FONT_GRADE_POINTS.get(font_grade, 0)
    if base == 0:
        return 0.0
    flash_mult = 1.10 if row["is_flash"] else 1.0
    return base * flash_mult - row["tries"] * 0.1


def monthly_top10(df):
    """Each month's 10 best-scoring sends, with `points` and `month` columns."""
    scored = df[df["is_ascent"].astype(bool)].copy()
    scored["points"] = (
        scored.apply(compute_points, axis=1) if len(scored) else pd.Series(dtype=float)
    )
    scored["month"] = pd.to_datetime(scored["session_date"]).dt.to_period("M")
    return (
        scored[scored["points"] > 0]
        .sort_values("points", ascending=False, kind="stable")
        .groupby("month")
        .head(10)
    )


def monthly_points_by_grade(top10):
    """Points per month (index: month start) per grade (columns: GRADE_ORDER)."""
    pivot = (
        top10.groupby(["month", "font_grade"], observed=True)["points"]
        .sum()
        .unstack(fill_value=0)
    )
    pivot.columns = pivot.columns.astype(str)
    pivot = pivot.reindex(columns=GRADE_ORDER, fill_value=0.0)
    pivot.index = pivot.index.to_timestamp()
    return pivot


# --- Benchmarks --------------------------------------------------------------

def benchmark_first_sends(df):
    """First send of each benchmark climb, in date order, numbered."""
    sent = df[df["is_benchmark"].astype(bool) & df["is_ascent"].astype(bool)]
    first = (
        sent.sort_values("date", kind="stable")
        .drop_duplicates(subset="climb_name", keep="first")
        .copy()
    )
    first["cumulative"] = range(1, len(first) + 1)
    return first


def benchmark_milestones(df):
    """When each grade's first benchmark was sent, and how long each step took.

    The baseline is the first climb ever logged, so the first step answers
    "how long from starting out to my first benchmark at this grade".
    """
    sent = df[df["is_benchmark"].astype(bool) & df["is_ascent"].astype(bool)]
    # font_grade is an ordered categorical, so this comes back in difficulty
    # order rather than the order the grades were first climbed.
    first_at_grade = (
        sent.dropna(subset=["font_grade"])
        .groupby("font_grade", observed=True)["date"]
        .min()
        .sort_index()
    )
    start = df["date"].min()
    dates = list(first_at_grade.values)
    prev = [start, *dates[:-1]]
    return pd.DataFrame({
        "grade": [str(g) for g in first_at_grade.index],
        "date": pd.to_datetime(dates),
        "gap_days": [(pd.Timestamp(d) - pd.Timestamp(p)).days for d, p in zip(dates, prev)],
        "elapsed_days": [(pd.Timestamp(d) - start).days for d in dates],
    })


# --- Session recap -----------------------------------------------------------

def _grade(value):
    return value if isinstance(value, str) else None


def latest_session(df):
    return df["session_date"].max()


def session_climbs(df, day):
    """One entry per problem climbed on `day`: sends hardest first, then the rest."""
    today = df[df["session_date"] == day].sort_values("date", kind="stable")
    climbs = []
    for (name, angle), g in today.groupby(["climb_name", "angle"], sort=False):
        sent_rows = g["is_ascent"].astype(bool).to_numpy()
        tries = g["tries"].astype(int).to_numpy()
        go = None
        if sent_rows.any():
            go = int(tries[: sent_rows.argmax() + 1].sum())
        climbs.append({
            "name": name,
            "angle": int(angle),
            "grade": _grade(g["font_grade"].iloc[0]),
            "rank": g["font_rank"].iloc[0],
            "is_benchmark": bool(g["is_benchmark"].astype(bool).any()),
            "sent": bool(sent_rows.any()),
            "tries": int(tries.sum()),
            "go": go,
            "flash": bool(g["is_flash"].iloc[0]),
        })

    def rank(c):
        return c["rank"] if pd.notna(c["rank"]) else -1.0

    sends = sorted((c for c in climbs if c["sent"]), key=lambda c: (-rank(c), c["name"]))
    rest = sorted((c for c in climbs if not c["sent"]), key=lambda c: (-c["tries"], c["name"]))
    for c in climbs:
        del c["rank"]
    return sends + rest


def session_recap(df, day):
    """Headline numbers for `day`, with averages over the sessions before it."""
    today = df[df["session_date"] == day]
    earlier = df[df["session_date"] < day]
    climbs = session_climbs(df, day)
    sends = [c for c in climbs if c["sent"]]
    hardest = None
    if sends:
        top = sends[0]
        hardest = {"name": top["name"], "grade": top["grade"], "go": top["go"]}

    per_day = earlier.groupby("session_date")
    has_history = earlier["session_date"].nunique() > 0
    return {
        "date": day.isoformat(),
        "angles": sorted(int(a) for a in today["angle"].unique()),
        "logs": len(today),
        "sends": int(today["is_ascent"].astype(bool).sum()),
        "benchmark_flashes": int((today["is_flash"] & today["is_benchmark"].astype(bool)).sum()),
        "hardest": hardest,
        "avg_logs": float(per_day.size().mean()) if has_history else None,
        "avg_sends": (
            float(per_day["is_ascent"].sum().mean()) if has_history else None
        ),
    }


def _month_total(df, month):
    top = monthly_top10(df)
    return float(top.loc[top["month"] == month, "points"].sum())


def personal_bests(df, day):
    """Firsts and records set on `day`, as lines to show on the page."""
    bests = []
    today = df[df["session_date"] == day]
    earlier = df[df["session_date"] < day]
    today_sent = today[today["is_ascent"].astype(bool)]

    # Hardest grade sent today that was never sent before.
    sent_before = set(earlier.loc[earlier["is_ascent"].astype(bool), "font_grade"].dropna())
    new = today_sent.dropna(subset=["font_rank"])
    new = new[~new["font_grade"].isin(sent_before)]
    if len(new):
        grade = str(new.sort_values("font_rank")["font_grade"].iloc[-1])
        bests.append({"kind": "new_grade", "grade": grade, "text": f"First {grade} send"})

    milestones = benchmark_milestones(df)
    for i, m in milestones.iterrows():
        if (m["date"] - SESSION_DAY_OFFSET).date() != day:
            continue
        after = milestones["grade"].iloc[i - 1] if i > 0 else "starting out"
        bests.append({
            "kind": "benchmark_grade",
            "grade": m["grade"],
            "gap_days": int(m["gap_days"]),
            "text": f"First {m['grade']} benchmark · {int(m['gap_days'])} days after {after}",
        })

    month = pd.Period(day, freq="M")
    top = monthly_top10(df)
    totals = top.groupby("month")["points"].sum()
    if month in totals.index and len(totals) > 1:
        total = float(totals[month])
        others = totals.drop(month)
        without_today = _month_total(df[df["session_date"] != day], month)
        if total > others.max() and total > without_today:
            bests.append({
                "kind": "best_month",
                "points": round(total, 1),
                "text": f"Best month yet · {round(total)} pts",
            })

    for (name, angle), g in today_sent.groupby(["climb_name", "angle"]):
        before = earlier[(earlier["climb_name"] == name) & (earlier["angle"] == angle)]
        if len(before) == 0 or before["is_ascent"].astype(bool).any():
            continue
        sessions = before["session_date"].nunique() + 1
        grade = _grade(g["font_grade"].iloc[0])
        label = f"{name} ({grade})" if grade else name
        bests.append({
            "kind": "project_ticked",
            "name": name,
            "grade": grade,
            "sessions": int(sessions),
            "text": f"Project ticked: {label} after {sessions} sessions",
        })
    return bests
