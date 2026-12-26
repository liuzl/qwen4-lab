"""Offline audit of paired native Strata requests and file-tier counters."""

import json
import math
import re
from pathlib import Path
from statistics import median

HERE = Path(__file__).resolve().parent


def check(condition, reason):
    if not condition:
        raise ValueError(reason)


def load():
    rows = [
        json.loads(line) for line in (HERE / "paired.jsonl").read_text().splitlines()
    ]
    schedule = [
        (size, v, m)
        for size in (16, 64, 256)
        for v, order in enumerate(("BCDA", "ADCB"))
        for m in order
    ]
    check(
        [(r["size"], r["version"], r["mode"]) for r in rows] == schedule,
        "incomplete or reordered trial",
    )
    log = (HERE / "counters.txt").read_text()
    counts = re.findall(r"prompt (\d+) tokens = 0 reused", log)
    totals = re.findall(r"files \d+ blobs ([\d.]+) MB read", log)
    check(len(counts) == len(totals) == 30, "incomplete engine telemetry")
    full = {(r["size"], r["version"]): r["raw"] for r in rows if r["mode"] == "A"}
    last = None
    i = 0
    for r in rows:
        size, v, mode = r["size"], r["version"], r["mode"]
        check(r["expected"] == ("1001", "0110")[v], "wrong reference answer")
        check(
            bool(r["fallback"]) == bool(r["missing"]) == (mode == "C"),
            "unexpected routing",
        )
        check(mode == "A" or 0 < r["context_tokens"] <= 1536, "budget exceeded")
        if mode == "A":
            check(
                size * 1024 - 1024 < r["raw"]["input_tokens"] < size * 1024,
                "length mismatch",
            )
        if r["fallback"]:
            check(
                r["fallback"]["sha256"] == full[size, v]["sha256"],
                "mismatched fallback",
            )
        r["cold_s"] = r["selection_s"] + r["build_s"]
        for result in (r["raw"], r["fallback"]):
            if result is None:
                continue
            parts = result["raw_done"].split()
            check(
                int(counts[i]) == result["input_tokens"] == int(parts[2]), "input count"
            )
            check(int(parts[8]) == result["reused"] == 0, "prefix reuse")
            check(
                result["generated"] == int(parts[1]) == len(result["output_ids"]),
                "output count",
            )
            check(
                result["output_ids"]
                == [15 + int(bit) for bit in result["answer"]] + [248046],
                "answer mismatch",
            )
            check(
                0 < result["ttft"] <= result["elapsed_s"]
                and math.isfinite(result["elapsed_s"]),
                "timing",
            )
            total = float(totals[i])
            if last is not None:
                check(total >= last, "counter reset")
                result["read_mb"] = total - last
            last = total
            i += 1
            r["cold_s"] += result["encode_s"] + result["elapsed_s"]
        r["served"] = (r["fallback"] or r["raw"])["answer"]
    return rows


def diagnose(rows):
    control = {(r["size"], r["version"]): r for r in rows if r["mode"] == "D"}
    trials = [
        json.loads(line) for line in (HERE / "diagnose.jsonl").read_text().splitlines()
    ]
    keys = {(r["size"], r["version"], r["flip"], r["mode"]) for r in trials}
    expected = {
        (size, v, flip, mode)
        for size, v in control
        for flip in (False, True)
        for mode in ("history", "latest")
    }
    check(keys == expected and len(trials) == 24, "diagnostic coverage")
    for r in trials:
        ref = control[r["size"], r["version"]]
        correct = ref["expected"]
        if r["flip"]:
            correct = correct[:2] + str(1 - int(correct[2])) + correct[3:]
        elif r["mode"] == "history":
            check(r["raw"]["sha256"] == ref["raw"]["sha256"], "control drift")
        check(
            r["expected"] == correct and r["raw"]["reused"] == 0, "diagnostic reference"
        )
        raw = r["raw"]
        check(
            raw["output_ids"] == [15 + int(bit) for bit in raw["answer"]] + [248046],
            "diagnostic tokens",
        )
    for mode in ("history", "latest"):
        group = [r for r in trials if r["mode"] == mode]
        exact = sum(r["expected"] == r["raw"]["answer"] for r in group)
        errors = [
            sum(r["expected"][i] != r["raw"]["answer"][i] for r in group)
            for i in range(4)
        ]
        pairs = {
            (r["size"], r["version"], r["flip"]): r["raw"]["answer"] for r in group
        }
        unrelated = 0
        for size, version in control:
            before = pairs[size, version, False]
            after = pairs[size, version, True]
            unrelated += any(before[i] != after[i] for i in (0, 1, 3))
        print(
            mode,
            "exact",
            exact,
            "/12; errors per decision",
            errors,
            "unrelated changes",
            unrelated,
            "/6",
        )


def main():
    rows = load()
    diagnose(rows)
    for mode in "ABCD":
        group = [r for r in rows if r["mode"] == mode]
        latencies = sorted(r["cold_s"] for r in group)
        raw = sum(r["raw"]["answer"] == r["expected"] for r in group)
        served = sum(r["served"] == r["expected"] for r in group)
        failures = sum(
            not r["fallback"] and r["served"] != r["expected"] for r in group
        )
        fallback = sum(bool(r["fallback"]) for r in group)
        print(
            f"{mode} raw {raw}/6 served {served}/6 retries {fallback} direct errors {failures} "
            f"p50 {median(latencies):.3f}s nearest-rank p95 {latencies[-1]:.3f}s"
        )
        for size in (16, 64, 256):
            pair = [r for r in group if r["size"] == size]
            bits = [r["raw"]["answer"] for r in pair]
            reads = [
                round(r["raw"]["read_mb"], 1) for r in pair if "read_mb" in r["raw"]
            ]
            print(
                size,
                bits,
                "raw file MB",
                reads,
                "cold s",
                [round(r["cold_s"], 3) for r in pair],
                "index reused s",
                [round(r["cold_s"] - r["build_s"], 3) for r in pair],
            )
    print(
        "Min free / commit MiB",
        *[
            min(v[key] for r in rows for v in (r["raw"], r["fallback"]) if v)
            for key in ("min_free_mib", "min_commit_mib")
        ],
    )


if __name__ == "__main__":
    main()
