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


class TestPoints(unittest.TestCase):
    def test_points_flash_bonus(self):
        df = logs(("2026-01-01 10:00", "Flash", "6c+/V5", 1, True),
                  ("2026-01-01 10:10", "Work", "6c+/V5", 3, True),
                  ("2026-01-01 10:20", "Easy", "5c/V2", 1, True))
        pts = {r.climb_name: ls.compute_points(r) for _, r in df.iterrows()}
        self.assertAlmostEqual(pts["Flash"], 75 * 1.10 - 0.1)
        self.assertAlmostEqual(pts["Work"], 75 - 0.3)
        self.assertEqual(pts["Easy"], 0)

    def test_top10_caps_each_month(self):
        rows = [(f"2026-03-{d:02d} 10:00", f"C{d}", "6a/V3", d, True)
                for d in range(1, 13)]
        top = ls.monthly_top10(logs(*rows))
        self.assertEqual(len(top), 10)
        # Fewer tries scores higher, so the two 11- and 12-try sends drop out.
        self.assertEqual(sorted(top["climb_name"]), sorted(f"C{d}" for d in range(1, 11)))

    def test_points_by_grade_has_all_columns(self):
        top = ls.monthly_top10(logs(("2026-03-01 10:00", "A", "6a/V3", 2, True)))
        pivot = ls.monthly_points_by_grade(top)
        self.assertEqual(list(pivot.columns), ls.GRADE_ORDER)
        self.assertGreater(pivot["6A"].iloc[0], 0)
        self.assertEqual(pivot.drop(columns="6A").to_numpy().sum(), 0)


class TestBenchmarks(unittest.TestCase):
    def test_milestones_gap_days(self):
        df = logs(("2025-01-01 10:00", "Warmup", "5c/V2", 1, True),
                  ("2025-01-11 10:00", "B1", "6a/V3", 2, True, True),
                  ("2025-01-31 10:00", "B2", "6b/V4", 2, True, True))
        m = ls.benchmark_milestones(df)
        self.assertEqual(list(m["grade"]), ["6A", "6B"])
        self.assertEqual(list(m["gap_days"]), [10, 20])
        self.assertEqual(list(m["elapsed_days"]), [10, 30])

    def test_first_sends_dedupes_repeats(self):
        df = logs(("2025-01-11 10:00", "B1", "6a/V3", 2, True, True),
                  ("2025-02-11 10:00", "B1", "6a/V3", 1, True, True))
        first = ls.benchmark_first_sends(df)
        self.assertEqual(len(first), 1)
        self.assertEqual(first["date"].iloc[0], pd.Timestamp("2025-01-11 10:00"))
        self.assertEqual(list(first["cumulative"]), [1])


class TestSession(unittest.TestCase):
    def test_session_climbs_one_row_per_problem(self):
        df = logs(("2026-01-01 10:00", "Proj", "6c/V5", 2, False),
                  ("2026-01-01 10:10", "Proj", "6c/V5", 3, True),
                  ("2026-01-01 10:20", "Flashy", "6a/V3", 1, True),
                  ("2026-01-01 10:30", "Nope", "6b/V4", 4, False))
        climbs = ls.session_climbs(df, date(2026, 1, 1))
        self.assertEqual([c["name"] for c in climbs], ["Proj", "Flashy", "Nope"])
        proj, flashy, nope = climbs
        self.assertEqual(
            (proj["sent"], proj["tries"], proj["go"], proj["flash"]), (True, 5, 5, False))
        self.assertEqual((flashy["go"], flashy["flash"]), (1, True))
        self.assertEqual((nope["sent"], nope["go"], nope["tries"]), (False, None, 4))

    def test_recap_compares_with_earlier_sessions(self):
        rows = [(f"2026-01-01 10:{i:02d}", f"A{i}", "6a/V3", 1, True) for i in range(4)]
        rows += [(f"2026-01-02 10:{i:02d}", f"B{i}", "6a/V3", 1, True) for i in range(6)]
        rows += [(f"2026-01-03 10:{i:02d}", f"C{i}", "6a/V3", 1, True) for i in range(10)]
        recap = ls.session_recap(logs(*rows), date(2026, 1, 3))
        self.assertEqual(recap["logs"], 10)
        self.assertEqual(recap["avg_logs"], 5.0)
        self.assertEqual(recap["angles"], [40])

    def test_recap_no_sends(self):
        df = logs(("2026-01-01 10:00", "A", "6a/V3", 1, True),
                  ("2026-01-02 10:00", "B", "6b/V4", 3, False))
        recap = ls.session_recap(df, date(2026, 1, 2))
        self.assertEqual(recap["sends"], 0)
        self.assertIsNone(recap["hardest"])

    def test_first_session_has_no_average(self):
        df = logs(("2026-01-01 10:00", "A", "6a/V3", 1, True),
                  ("2026-01-01 10:10", "B", "6b/V4", 2, True))
        day = date(2026, 1, 1)
        self.assertIsNone(ls.session_recap(df, day)["avg_logs"])
        new = [b for b in ls.personal_bests(df, day) if b["kind"] == "new_grade"]
        self.assertEqual([b["grade"] for b in new], ["6B"])

    def test_project_ticked(self):
        df = logs(("2026-01-01 10:00", "Proj", "6c/V5", 3, False),
                  ("2026-01-03 10:00", "Proj", "6c/V5", 2, True))
        ticked = [b for b in ls.personal_bests(df, date(2026, 1, 3))
                  if b["kind"] == "project_ticked"]
        self.assertEqual(len(ticked), 1)
        self.assertEqual((ticked[0]["name"], ticked[0]["sessions"]), ("Proj", 2))

    def test_ungraded_climb_listed(self):
        df = logs(("2026-01-01 10:00", "Mystery", None, 2, True))
        (entry,) = ls.session_climbs(df, date(2026, 1, 1))
        self.assertIsNone(entry["grade"])
        self.assertIsNotNone(ls.session_recap(df, date(2026, 1, 1))["hardest"])

    def test_latest_session(self):
        df = logs(("2026-01-01 10:00", "A", "6a/V3", 1, True),
                  ("2026-01-05 01:00", "B", "6a/V3", 1, True))
        self.assertEqual(ls.latest_session(df), date(2026, 1, 4))


if __name__ == "__main__":
    unittest.main()
