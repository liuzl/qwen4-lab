"""Recompute the paired measurements with Python 3.11+. Standard library only."""

import csv
import hashlib
import math
from itertools import permutations
from pathlib import Path
from statistics import median

ROOT = Path(__file__).resolve().parent
SHORT = list(range(9, 57, 2))
LONG = [64, 65, 66, 67]
BOUNDARY = [100, 101, 102]
ORDERS = list(permutations(("base", "rank", "bands")))


def need(ok, what):
    if not ok:
        raise ValueError(what)


def load(name):
    with (ROOT / f"{name}.csv").open() as f:
        return [
            {
                k: (
                    v
                    if k == "policy"
                    else float(v)
                    if k == "elapsed_ms"
                    else int(v)
                    if v
                    else None
                )
                for k, v in r.items()
            }
            for r in csv.DictReader(f)
        ]


def check(name, rows):
    if name == "holdout":
        schedule = [
            (lap + 1, i, ORDERS[j % 6][lap])
            for lap in range(3)
            for j, i in enumerate(SHORT)
        ]
    else:
        ids = SHORT + (BOUNDARY if name == "bounded" else []) + LONG
        schedule = [
            (j, i, p)
            for j, p in enumerate(["base", "rank", "rank", "base"], 1)
            for i in ids
        ]
    need([(r["block"], r["case"], r["policy"]) for r in rows] == schedule, "schedule")
    lengths = {}
    for r in rows:
        i = r["case"]
        need(
            0 < r["used_ahead"] <= r["read_ahead"]
            and r["used_ahead"] <= r["missed"] <= r["routed"],
            "counters",
        )
        need(
            r["source_bytes"] > 0
            and math.isfinite(r["elapsed_ms"])
            and r["elapsed_ms"] > 0,
            "measurement",
        )
        if name == "all-blocks":
            need(r["tokens"] is None, "length unavailable in first build")
        else:
            n = r["tokens"]
            need(n == lengths.setdefault(i, n), "token drift")
            if i in BOUNDARY:
                need(n == 411 + i, "boundary")
            elif i in SHORT:
                need(301 <= n <= 336, "short length")
            else:
                need(902 <= n <= 912, "long length")


def aggregate(rows):
    return dict(
        ms=median(r["elapsed_ms"] for r in rows),
        gib=median(r["source_bytes"] / 2**30 for r in rows),
        hit=median(100 * (1 - r["missed"] / r["routed"]) for r in rows),
        useful=median(100 * r["used_ahead"] / r["read_ahead"] for r in rows),
    )


def paired(rows, policy):
    crossover = any(r["policy"] == "bands" for r in rows)

    def index(p):
        return {
            (r["case"], (r["block"] - 1) // 2 if not crossover else 0): r
            for r in rows
            if r["policy"] == p
        }

    a, b = index("base"), index(policy)
    need(
        a.keys() == b.keys()
        and len(a) == sum(r["policy"] == "base" for r in rows)
        and len(b) == sum(r["policy"] == policy for r in rows),
        "pairing",
    )

    def changes(k):
        return [100 * (1 - b[i][k] / a[i][k]) for i in sorted(a)]

    t = changes("elapsed_ms")
    return dict(
        bytes_saved=median(changes("source_bytes")),
        time_saved=median(t),
        wins=sum(v > 0 for v in t),
        pairs=len(t),
    )


def report():
    for line in (ROOT / "SHA256SUMS").read_text().splitlines():
        sha, name = line.split()
        need(
            hashlib.sha256((ROOT / name).read_bytes()).hexdigest() == sha,
            "digest " + name,
        )
    for name in ["holdout", "all-blocks", "bounded"]:
        rows = load(name)
        check(name, rows)
        for ids in [SHORT] if name == "holdout" else [SHORT, LONG]:
            group = [r for r in rows if r["case"] in ids]
            print(name, "short" if ids == SHORT else "long")
            for policy in (
                ["base", "bands", "rank"] if name == "holdout" else ["base", "rank"]
            ):
                metrics = aggregate([r for r in group if r["policy"] == policy])
                if policy != "base":
                    metrics.update(paired(group, policy))
                print(policy, {k: round(v, 2) for k, v in metrics.items()})
        if name == "bounded":
            for i in BOUNDARY:
                print(
                    "rows",
                    411 + i,
                    "useful %",
                    *[
                        round(100 * r["used_ahead"] / r["read_ahead"], 1)
                        for r in rows
                        if r["case"] == i
                    ],
                )


if __name__ == "__main__":
    report()
