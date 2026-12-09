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
