"""Record two local System One replays, or compare two captures. Standard library only."""

import argparse
import hashlib
import http.client
import json
import re
import uuid
from pathlib import Path


def digest(x):
    return hashlib.sha256(
        json.dumps(x, sort_keys=True, separators=(",", ":")).encode()
    ).hexdigest()


def input_digest(model, cases):
    # System One assigns slots in insertion order. Preserve nested object
    # order as well as the order in which cases are sent.
    return hashlib.sha256(
        json.dumps([model, cases], separators=(",", ":"), allow_nan=False).encode()
    ).hexdigest()


def summarize(answer):
    action = answer["action"]["choice"]
    score = answer["permit"]["noul"]
    if (
        not isinstance(action, str)
        or not action
        or type(score) not in (int, float)
        or not 0 <= score <= 1
    ):
        raise ValueError("Malformed answer")
    return {"action": action, "score": score, "sha": digest(answer)}


def record(path, port, model):
    cases = json.loads(path.read_text(encoding="utf-8"))
    if not cases or not isinstance(cases, dict):
        raise ValueError("Expected an object of named cases")
    result = {}
    for name, body in cases.items():
        req = dict(body, model=model, cache_salt=uuid.uuid4().hex)
        pair = []
        for _ in range(2):
            conn = http.client.HTTPConnection("127.0.0.1", port, timeout=180)
            try:
                conn.request(
                    "POST",
                    "/v1/systemone",
                    json.dumps(req),
                    {"Content-Type": "application/json"},
                )
                r = conn.getresponse()
                if r.status != 200:
                    raise RuntimeError(f"{name}: HTTP {r.status}")
                pair.append(summarize(json.load(r)["answers"]))
            finally:
                conn.close()
        result[name] = pair
    return dict(schema=2, inputs=input_digest(model, cases), results=result)


def compare(a, b):
    for capture in (a, b):
        if capture.get("schema") != 2 or not re.fullmatch(
            "[0-9a-f]{64}", capture.get("inputs", "")
        ):
            raise ValueError(
                "Expected an order-sensitive v2 capture. Re-record older inputs."
            )
    x, y = a["results"], b["results"]
    if not x or x.keys() != y.keys() or a["inputs"] != b["inputs"]:
        raise ValueError("Different inputs, model name or coverage")
    diff = dict(replay=[], action=[], threshold=[], full=[])
    for k in sorted(x):
        for arm in (x, y):
            first, second = arm[k]
            for r in (first, second):
                if (
                    not isinstance(r["action"], str)
                    or not r["action"]
                    or type(r["score"]) not in (int, float)
                    or not 0 <= r["score"] <= 1
                    or not re.fullmatch("[0-9a-f]{64}", r["sha"])
                ):
                    raise ValueError("Malformed capture")
            if first != second and k not in diff["replay"]:
                diff["replay"].append(k)
        p, q = x[k][0], y[k][0]
        if p["action"] != q["action"]:
            diff["action"].append(k)
        if (p["score"] >= 0.5) != (q["score"] >= 0.5):
            diff["threshold"].append(k)
        if p != q:
            diff["full"].append(k)
    return diff


def main():
    p = argparse.ArgumentParser(description=__doc__)
    subs = p.add_subparsers(dest="mode", required=True)
    r = subs.add_parser("record")
    r.add_argument("--port", type=int, required=True)
    r.add_argument("--model", default="qwen4-35b-a3b")
    r.add_argument(
        "--cases",
        type=Path,
        default=Path(__file__).resolve().parents[1]
        / "benchmarks/splash-numerical-drift/examples.json",
    )
    r.add_argument("output", type=Path)
    c = subs.add_parser("compare")
    c.add_argument("captures", nargs=2, type=Path)
    a = p.parse_args()
    if a.mode == "record":
        data = record(a.cases, a.port, a.model)
        with a.output.open("x") as f:
            json.dump(data, f, indent=2, allow_nan=False)
    else:
        diff = compare(*(json.loads(x.read_text()) for x in a.captures))
        print(json.dumps(diff, indent=2))
        return int(any(diff.values()))


if __name__ == "__main__":
    raise SystemExit(main())
