import unittest

from tools.kilter_logbook import rows


def put(id_, **row):
    return {"op": "PUT", "id": id_, "row": row}


class TestRows(unittest.TestCase):
    def test_later_put_replaces_earlier(self):
        tables = {"logs": [put("a", attempts=2), put("a", attempts=3), put("b", attempts=1)]}
        self.assertEqual(rows(tables, "logs"), [{"attempts": 3}, {"attempts": 1}])

    def test_remove_drops_row(self):
        tables = {"logs": [put("a", attempts=2), {"op": "REMOVE", "id": "a", "row": None}]}
        self.assertEqual(rows(tables, "logs"), [])

    def test_missing_table_is_empty(self):
        self.assertEqual(rows({}, "logs"), [])
