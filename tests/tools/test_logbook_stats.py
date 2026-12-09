import math
import unittest
from datetime import date

import pandas as pd

from tools import logbook_stats as ls


def logs(*rows):
    """Build a prepared logbook from short tuples.

    Each tuple is (date, climb_name, displayed_grade, tries, is_ascent,
    is_benchmark=False, angle=40).
    """
    records = []
    for r in rows:
        when, name, grade, tries, sent, *rest = r
        bench = rest[0] if rest else False
        angle = rest[1] if len(rest) > 1 else 40
        records.append({
            "board": "kilter", "angle": angle, "climb_name": name,
            "date": pd.Timestamp(when), "logged_grade": None,
            "displayed_grade": grade, "is_benchmark": bench, "tries": tries,
            "is_mirror": False, "sessions_count": 1, "tries_total": tries,
            "is_repeat": False, "is_ascent": sent, "comment": None,
        })
    return ls.prepare(pd.DataFrame(records))


class TestGrades(unittest.TestCase):
    def test_parse_font_grade(self):
        self.assertEqual(ls.parse_font_grade("5c/V2"), "5C")
        self.assertEqual(ls.parse_font_grade("6a+/V3"), "6A+")
        self.assertTrue(math.isnan(ls.parse_font_grade(None)))

    def test_missing_grade_does_not_raise(self):
        df = logs(("2026-01-01 10:00", "Mystery", None, 1, True),
                  ("2026-01-01 10:05", "Known", "6a/V3", 1, True))
        self.assertTrue(math.isnan(df.loc[df.climb_name == "Mystery", "font_rank"].iloc[0]))
        self.assertEqual(ls.summary(df)["logs"], 2)


class TestSessionDay(unittest.TestCase):
    def test_session_day_shifts_early_utc_back(self):
        df = logs(("2025-05-05 00:58", "A", "5c/V2", 1, True),
                  ("2025-05-04 22:00", "B", "5c/V2", 1, True),
                  ("2026-12-09 11:14", "C", "5c/V2", 1, True))
        days = dict(zip(df.climb_name, df.session_date))
        self.assertEqual(days["A"], date(2025, 5, 4))
        self.assertEqual(days["B"], date(2025, 5, 4))
        self.assertEqual(days["C"], date(2026, 12, 9))


class TestFlash(unittest.TestCase):
    def test_flash_only_when_first_log_of_climb_that_day(self):
        df = logs(("2026-01-01 10:00", "A", "6a/V3", 1, False),
                  ("2026-01-01 10:10", "A", "6a/V3", 1, True),
                  ("2026-01-01 10:20", "B", "6a/V3", 1, True),
                  ("2026-01-02 10:00", "A", "6a/V3", 1, True))
        flags = list(zip(df.climb_name, df.session_date, df.is_flash))
        self.assertEqual(flags, [
            ("A", date(2026, 1, 1), False),
            ("A", date(2026, 1, 1), False),
            ("B", date(2026, 1, 1), True),
            ("A", date(2026, 1, 2), True),
        ])


class TestSummary(unittest.TestCase):
    def test_summary_counts(self):
        df = logs(("2026-01-01 10:00", "A", "6a/V3", 1, True),
                  ("2026-01-01 10:10", "B", "6b/V4", 3, True),
                  ("2026-01-01 10:20", "C", "6c/V5", 2, False))
        s = ls.summary(df)
        self.assertEqual(
            (s["sessions"], s["logs"], s["ascents"], s["flashes"]), (1, 3, 2, 1))
        self.assertAlmostEqual(s["send_rate"], 2 / 3)
        self.assertEqual(s["highest_grade"], "6B")

    def test_grade_stats_rates(self):
        df = logs(("2026-01-01 10:00", "A", "6a/V3", 1, True),
                  ("2026-01-01 10:10", "B", "6a/V3", 2, False))
        row = ls.grade_stats(df).set_index("font_grade").loc["6A"]
        self.assertAlmostEqual(row["send_rate"], 0.5)
        self.assertAlmostEqual(row["flash_rate"], 0.5)


if __name__ == "__main__":
    unittest.main()
