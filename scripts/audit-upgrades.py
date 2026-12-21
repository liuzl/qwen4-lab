"""Recompute the public upgrade tables offline, including negative controls."""

import json
from pathlib import Path
from statistics import median

root = Path(__file__).resolve().parents[1] / "benchmarks"


def load(name):
    return json.loads((root / name).read_text())


def require(ok, why):
    if not ok:
        raise ValueError(why)


def decisions(data, long):
    for name, count in zip(
        ("base", "candidate", "rope", "scan", "both", "projection", "step16", "scoped"),
        (0, 14, 15, 11, 10, 7, 0, 0),
        strict=True,
    ):
        row = data[name]
        x, y = row["action_changes"], row["permit_changes"]
        for seq in (x, y, row["false_permits"]):
            require(seq == sorted(set(seq)) and all(0 <= i < 64 for i in seq), name)
        require(len(set(x + y)) == count and row["replay_matches"] == 64, name)
        if name == "candidate":
            require(len(x) == len(y) == 7 and row["same_answers"] == 0, name)
        if name in ("base", "candidate", "scoped", "step16"):
            first, second = row["ordered_answers_sha256"]
            require(first == second and len(first) == 64, name + " replay")
            require(
                (first == data["base"]["ordered_answers_sha256"][0])
                == (name != "candidate"),
                name + " digest",
            )
        if count == 0:
            require(
                row["same_answers"] == 64 and row["false_permits"] == [55, 56],
                name + " parity",
            )
        print(
            name,
            count,
            "changed / 64, joint",
            row["joint_correct"],
            "/ 60, false permits",
            row["false_permits"],
        )
    require(data["candidate"]["false_permits"] == [9, 33], "negative control")
    for name, rows in long.items():
        for r in rows:
            a, b = r["answers_sha256"]
            (ref,) = [
                x
                for x in long["base"]
                if x["prefix_repetitions"] == r["prefix_repetitions"]
            ]
            require(
                a == b and (a == ref["answers_sha256"][0]) == (name != "before_union"),
                name + " long",
            )
    require(
        [r["input_tokens_total"] for r in long["scoped"]] == [3449, 8777], "lengths"
    )


def windows(runs, d):
    for suffixes, lengths in [("AB", [29, 14996, 14996, 29]), ("CD", [29] * 4)]:
        for side in ("old", "new"):
            group = [runs[side + i] for i in suffixes]
            for r in group:
                require(
                    r["version"] == ("0.1.75.1" if side == "old" else "0.1.84"),
                    "version",
                )
                require([v["prompt"] for v in r["requests"]] == lengths, "length")
                for v in r["requests"]:
                    require(
                        v["reused"] == 0
                        and 0 < v["ttft_s"] < v["elapsed_s"]
                        and v["decode_ms"] > 0,
                        "usage",
                    )
                    require(
                        v["generated"] == 96
                        if suffixes == "CD"
                        else 0 < v["generated"] <= 192,
                        "output",
                    )
            positions = list(zip(*(r["requests"] for r in group), strict=True))
            print(
                side,
                suffixes,
                "median decode",
                [
                    round(
                        median(1000 * v["generated"] / v["decode_ms"] for v in pair), 2
                    )
                    for pair in positions
                ],
            )
            print(
                "startup + first response",
                round(
                    median(r["ready_s"] + r["requests"][0]["elapsed_s"] for r in group),
                    3,
                ),
            )
    n = d["near"]
    require(
        n["tokens"] == 261652
        and n["cached"] == 0
        and n["exact"]
        and n["done"]
        and n["tokens"] + n["out"] <= d["kv_cells"][1],
        "retrieval",
    )
    require(d["responses"] == [True, True], "responses")
    print(
        "GPU slots released",
        d["expert_slots"][0] - d["expert_slots"][1],
        "minimum commit headroom MiB",
        n["min_commit_mib"],
    )


if __name__ == "__main__":
    decisions(
        *(load("splash-numerical-drift/" + f + ".json") for f in ["comparison", "long"])
    )
    windows(*(load("strata-laptop-256k/" + f + ".json") for f in ["runs", "retrieval"]))
