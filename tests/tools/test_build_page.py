import json
import unittest

from tests.tools.test_logbook_stats import logs
from tools.build_page import build_payload, render

TEMPLATE = (
    "<html><script src='x.js'></script>"
    "<script>const DATA = /*__PAYLOAD__*/null;</script></html>"
)


def sample():
    return logs(
        ("2026-01-01 10:00", "A", "6a/V3", 1, True, True),
        ("2026-01-01 10:10", "B", "6b/V4", 3, False),
        ("2026-02-01 10:00", "A", "6a/V3", 1, True, True),
        ("2026-02-01 10:10", "B", "6b/V4", 2, True),
    )


class TestPayload(unittest.TestCase):
    def test_payload_is_json_and_has_sections(self):
        payload = build_payload(sample())
        json.dumps(payload)
        for key in ("generated_at", "recap", "climbs", "bests", "summary", "charts"):
            self.assertIn(key, payload)
        for key in ("grade_progression", "monthly_points", "milestones", "send_rate",
                    "sessions_per_month", "tries", "angles", "top_routes", "font_order"):
            self.assertIn(key, payload["charts"])

    def test_payload_no_sends_session(self):
        df = logs(("2026-01-01 10:00", "A", "6a/V3", 1, True),
                  ("2026-01-02 10:00", "B", "6b/V4", 3, False))
        payload = build_payload(df)
        self.assertIsNone(payload["recap"]["hardest"])
        render(payload, TEMPLATE)


class TestGradeOrder(unittest.TestCase):
    def test_monthly_points_carries_grade_order(self):
        from tools import logbook_stats as ls
        payload = build_payload(sample())
        self.assertEqual(payload["charts"]["monthly_points"]["grade_order"], ls.GRADE_ORDER)


class TestRender(unittest.TestCase):
    def test_render_escapes_script_close(self):
        df = logs(("2026-01-01 10:00", "x</script><b>", "6a/V3", 1, True))
        html = render(build_payload(df), TEMPLATE)
        self.assertIn("\\u003c/script>", html)
        self.assertEqual(html.count("</script>"), TEMPLATE.count("</script>"))
        self.assertNotIn("/*__PAYLOAD__*/", html)


if __name__ == "__main__":
    unittest.main()
