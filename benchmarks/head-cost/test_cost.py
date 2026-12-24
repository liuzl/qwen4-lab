from audit import read, groups, phases, timing, transfer
from statistics import median
import unittest


class Check(unittest.TestCase):
    def test_medians(self):
        g = groups(read("requests"))
        self.assertEqual(
            [
                round(median(r["pct"] for r in g[k]), 2)
                for k in [(2, "short"), (4, "short"), (2, "long"), (4, "long")]
            ],
            [1.15, 1.22, 1.58, 1.41],
        )

    def test_bad_clock(self):
        row = read("requests")[0]
        for key, value in [
            ("elapsed_ms", 1),
            ("finite_ms", 99),
            ("graph_ms", "nan"),
            ("pieces", 2),
        ]:
            with self.assertRaises(ValueError):
                phases({**row, key: value})

    def test_matching(self):
        rows = read("requests")
        rows[72]["tokens"] = "333"
        with self.assertRaises(ValueError):
            groups(rows)

    def test_micro(self):
        self.assertEqual(round(transfer(read("transfer"))[1], 2), 35.61)

    def test_schedule(self):
        rows = read("timing")
        self.assertEqual(timing(rows)["S", "code"], 0.35)
        rows[2]["cached"] = "32"
        with self.assertRaises(ValueError):
            timing(rows)
