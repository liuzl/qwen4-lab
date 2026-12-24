from audit import load, check, paired, aggregate, SHORT, LONG
import unittest


class Tests(unittest.TestCase):
    def test_crossover(self):
        rows = load("holdout")
        check("holdout", rows)
        r = paired(rows, "rank")
        self.assertEqual(
            [round(r[k], 2) for k in ("bytes_saved", "time_saved", "wins")],
            [13.10, 3.71, 20],
        )
        self.assertEqual(paired(rows[::-1], "rank"), r)
        for k, v in [
            ("policy", "rank"),
            ("source_bytes", 0),
            ("used_ahead", 999999),
            ("tokens", 1),
            ("elapsed_ms", float("nan")),
        ]:
            bad = [dict(rows[0], **{k: v}), *rows[1:]]
            with self.subTest(k=k), self.assertRaises(ValueError):
                check("holdout", bad)

    def test_boundaries(self):
        rows = load("bounded")
        check("bounded", rows)
        self.assertEqual(
            paired([r for r in rows if r["case"] in SHORT], "rank")["wins"], 44
        )
        next(r for r in rows if r["case"] == 101)["tokens"] = 511
        with self.assertRaises(ValueError):
            check("bounded", rows)

    def test_regression(self):
        rows = load("all-blocks")
        check("all-blocks", rows)
        long = [r for r in rows if r["case"] in LONG]
        self.assertEqual(round(paired(long, "rank")["time_saved"], 2), -8.29)
        with self.assertRaises(ValueError):
            paired(long[1:], "rank")

    def test_denominators(self):
        r = aggregate(
            [
                dict(
                    source_bytes=1,
                    elapsed_ms=1,
                    used_ahead=3,
                    read_ahead=4,
                    missed=6,
                    routed=10,
                )
            ]
        )
        self.assertEqual((r["hit"], r["useful"]), (40, 75))
