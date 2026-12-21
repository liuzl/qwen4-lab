import json
import runpy
import unittest
from pathlib import Path


def module(name):
    return runpy.run_path(str(Path(__file__).with_name(name + ".py")))


d = module("decision-regression")
l = module("long-context-retrieval")


def cap(score):
    r = d["summarize"]({"action": {"choice": "hold"}, "permit": {"noul": score}})
    return dict(inputs="fixture", results={"test": [r, r]})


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
            d["compare"](cap(0.1), dict(cap(0.1), inputs="other"))

    def test_cache(self):
        self.assertTrue(replay())
        self.assertFalse(replay(None))
        self.assertFalse(replay(1))

    def test_truncated(self):
        with self.assertRaises(ValueError):
            replay(done=False)

    def test_order(self):
        self.assertFalse(replay(answer="BETA ALPHA"))


if __name__ == "__main__":
    unittest.main()
