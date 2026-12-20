"""Small offline negative controls for the published evidence."""
import unittest
import audit


class AuditTests(unittest.TestCase):
    def test_deadline(self):
        rows = audit.records("deferred-mix")
        rows[7]["decisions"][1]["ms"] = 5001
        with self.assertRaises(ValueError):
            audit.mixed(rows)

    def test_output(self):
        rows = audit.records("deferred")
        rows[1]["sha"] = "different"
        with self.assertRaises(ValueError):
            audit.wide(rows)

    def test_replay_is_not_a_hit(self):
        rows = audit.records("deferred")
        for row in rows:
            for item in row.get("results", [row]):
                item["cached"] = 0
        with self.assertRaises(ValueError):
            audit.wide(rows)

    def test_no_overlap(self):
        rows = audit.records("deferred-long")
        rows[2]["overlap"] = 0
        with self.assertRaises(ValueError):
            audit.overlap(rows)


if __name__ == "__main__":
    unittest.main()
