import io
import json
import runpy
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch


def module(name):
    return runpy.run_path(str(Path(__file__).with_name(name + ".py")))


d = module("decision-regression")
l = module("long-context-retrieval")


def cap(score):
    r = d["summarize"]({"action": {"choice": "hold"}, "permit": {"noul": score}})
    return dict(schema=2, inputs="a" * 64, results={"test": [r, r]})


def replay(cache=0, done=True, answer="ALPHA BETA"):
    row = {
        "choices": [{"delta": {"content": answer}}],
        "usage": {
            "prompt_tokens": 261652,
            "completion_tokens": 3,
            "prompt_tokens_details": {"cached_tokens": cache},
        },
    }
    return l["parse"](
        [b"data: " + json.dumps(row).encode()] + ([b"data: [DONE]"] if done else []),
        ["ALPHA", "BETA"],
        261000,
    )["passed"]


class Regression(unittest.TestCase):
    def test_flip(self):
        diff = d["compare"](cap(0.49), cap(0.50))
        self.assertEqual(diff["threshold"], ["test"])
        self.assertFalse(diff["action"])

    def test_replay(self):
        x = cap(0.1)
        x["results"]["test"][1] = cap(0.2)["results"]["test"][0]
        self.assertTrue(d["compare"](x, cap(0.1))["replay"])

    def test_inputs(self):
        with self.assertRaises(ValueError):
            d["compare"](cap(0.1), dict(cap(0.1), inputs="b" * 64))

    def test_cache(self):
        self.assertTrue(replay())
        self.assertFalse(replay(None))
        self.assertFalse(replay(1))

    def test_truncated(self):
        with self.assertRaises(ValueError):
            replay(done=False)

    def test_order(self):
        self.assertFalse(replay(answer="BETA ALPHA"))

    def test_slot_order(self):
        first = {"criteria": {"go": "proceed", "stop": "hold"}}
        other = {"criteria": dict(reversed(list(first["criteria"].items())))}
        self.assertNotEqual(
            d["input_digest"]("m", first), d["input_digest"]("m", other)
        )
        self.assertEqual(d["digest"](first), d["digest"](other))

    def test_public_examples(self):
        root = Path(__file__).resolve().parents[1] / "benchmarks/splash-numerical-drift"

        def read(k):
            return json.loads((root / f"{k}.json").read_text())

        a, b = read("off"), read("on")
        self.assertEqual(
            a["inputs"], d["input_digest"]("qwen4-35b-a3b", read("examples"))
        )
        diff = d["compare"](a, b)
        self.assertEqual(
            diff,
            dict(
                action=[], threshold=[], replay=[], full=["below", "equal", "missing"]
            ),
        )

    def test_legacy_capture(self):
        old = cap(0.1)
        del old["schema"]
        with self.assertRaises(ValueError):
            d["compare"](old, old)


audit = module("audit-upgrades")
win = module("windows-replay")


class Report(unittest.TestCase):
    def setUp(self):
        self.data, self.long = [
            audit["load"]("splash-numerical-drift/" + n + ".json")
            for n in ("comparison", "long")
        ]
        self.rows = audit["matrix_rows"]()

    def reject(self):
        with redirect_stdout(io.StringIO()), self.assertRaises(ValueError):
            audit["decisions"](self.data, self.long, self.rows)

    def test_impossible_total(self):
        self.data["candidate"]["joint_correct"] = 64
        self.reject()

    def test_wrong_scores(self):
        self.data["candidate"]["permit_examples"] = [0] * 3
        self.reject()

    def test_missing_negative(self):
        del self.long["before_union"]
        self.reject()

    def test_duplicate_case(self):
        self.rows[-1] = self.rows[-2]
        self.reject()

    def test_false_permit_swap(self):
        self.data["candidate"]["false_permits"] = [55, 56]
        self.reject()

    def test_request_clock(self):
        class Pipe:
            stdin = io.StringIO()
            stdout = io.StringIO("T 42\nDONE 1 2 4 100 stop 0 0 0\n")

        with patch.object(win["time"], "perf_counter", side_effect=[1, 1.4, 1.5]):
            result = win["run_pipe"](Pipe(), {"ids": [10, 20]}, 1)
        self.assertEqual(result["elapsed_s"], 0.5)
        self.assertAlmostEqual(result["ttft"], 0.4)

    def test_windows_table(self):
        runs = audit["load"]("strata-laptop-256k/runs.json")
        with TemporaryDirectory() as folder:
            paths = []
            for key in ["oldC", "oldD"]:
                r = runs[key]
                path = Path(folder) / key
                paths.append(path)
                path.write_text(
                    "".join(
                        json.dumps(
                            dict(
                                case="short",
                                input_tokens=v["prompt"],
                                ttft=v["ttft_s"],
                                ready_s=r["ready_s"],
                                limit=96,
                                **v,
                            )
                        )
                        + "\n"
                        for v in r["requests"]
                    )
                )
            with redirect_stdout(io.StringIO()) as out:
                win["summarize"](paths)
            self.assertIn("23.02 | 36.16 | 64.08 | 80.44 | 90.97", out.getvalue())
            paths[0].write_text(
                paths[0].read_text().replace('"generated": 96', '"generated": 95')
            )
            with self.assertRaises(ValueError):
                win["summarize"](paths)


if __name__ == "__main__":
    unittest.main()
