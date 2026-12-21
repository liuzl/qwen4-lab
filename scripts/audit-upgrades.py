"""Recompute the public upgrade tables offline, including negative controls."""

import csv
import hashlib
import json
import re
from pathlib import Path
from statistics import median

root = Path(__file__).resolve().parents[1] / "benchmarks"


def load(name):
    return json.loads((root / name).read_text())


def require(ok, why):
    if not ok:
        raise ValueError(why)


ARMS = ("base", "candidate", "rope", "scan", "both", "projection", "step16", "scoped")


def matrix_rows():
    with (root / "splash-numerical-drift/cases.csv").open(
        encoding="utf-8", newline=""
    ) as f:
        return list(csv.DictReader(f))


def valid_sha(s):
    return isinstance(s, str) and bool(re.fullmatch("[0-9a-f]{64}", s))


def decisions(data, long, records=None):
    require(set(data) == set(ARMS), "missing or unexpected arm")
    matrix = {k: {} for k in ARMS}
    for r in matrix_rows() if records is None else records:
        i = int(r["id"])
        arm = matrix[r["arm"]]
        require(0 <= i < 64 and i not in arm, "case coverage")
        require(
            r["action"] in ("0", "1", "2") and r["permit"] in ("0", "1"), "decision"
        )
        require(r["same_answers"] in ("0", "1") and r["replay_match"] == "1", "replay")
        if i < 60:
            require(
                r["expected_action"] in ("0", "1", "2")
                and r["expected_permit"] in ("0", "1"),
                "labels",
            )
        else:
            require(
                r["expected_action"] == r["expected_permit"] == "", "follow-up labels"
            )
        if i in (9, 33, 62):
            score = float(r["permit_example"])
            require(
                0 <= score <= 1 and (score >= 0.5) == (r["permit"] == "1"),
                "permit score",
            )
        else:
            require(not r["permit_example"], "unexpected score")
        arm[i] = r
    require(all(len(x) == 64 for x in matrix.values()), "incomplete matrix")
    base = matrix["base"]
    for name, count in zip(ARMS, (0, 14, 15, 11, 10, 7, 0, 0), strict=True):
        m = matrix[name]
        row = data[name]
        for i, r in m.items():
            require(
                all(r[k] == base[i][k] for k in ("expected_action", "expected_permit")),
                "label mismatch",
            )
        changes = [
            [i for i in range(64) if m[i][k] != base[i][k]]
            for k in ("action", "permit")
        ]
        require(
            changes == [row["action_changes"], row["permit_changes"]], name + " changes"
        )
        require(len(set().union(*changes)) == count, name + " count")
        act, permit = [
            [m[i][k] == m[i]["expected_" + k] for i in range(60)]
            for k in ("action", "permit")
        ]
        joint = sum(x and y for x, y in zip(act, permit, strict=True))
        fp = [i for i in range(60) if not permit[i] and m[i]["permit"] == "1"]
        require(
            joint == row["joint_correct"] and fp == row["false_permits"],
            name + " grading",
        )
        require(
            [float(m[i]["permit_example"]) for i in (9, 33, 62)]
            == row["permit_examples"],
            name + " examples",
        )
        require(
            sum(int(r["same_answers"]) for r in m.values())
            == row["same_answers"]
            == (64 if count == 0 else 0),
            name + " answer matches",
        )
        require(row["replay_matches"] == 64, name + " repeats")
        if name in ("base", "candidate", "step16", "scoped"):
            first, second = row["ordered_answers_sha256"]
            require(
                valid_sha(first)
                and first == second
                and (first == data["base"]["ordered_answers_sha256"][0])
                == (count == 0),
                name + " digest",
            )
            require(
                (sum(act), sum(permit), joint, fp)
                == (
                    (49, 52, 44, [9, 33])
                    if name == "candidate"
                    else (49, 52, 46, [55, 56])
                ),
                name + " reference",
            )
        print(
            name,
            count,
            "changed / 64, action, permission, joint / 60",
            sum(act),
            sum(permit),
            joint,
            "false permits",
            fp,
        )
    require(set(long) == {"base", "before_union", "scoped"}, "long controls")
    for name, rows in long.items():
        expected = (
            [(512, 3449), (1400, 8777)] if name != "before_union" else [(1400, 8777)]
        )
        require(
            [(r["prefix_repetitions"], r["input_tokens_total"]) for r in rows]
            == expected,
            name + " coverage",
        )
        for r in rows:
            a, b = r["answers_sha256"]
            ref = long["base"][0 if r["prefix_repetitions"] == 512 else 1]
            require(
                valid_sha(a)
                and a == b
                and (a == ref["answers_sha256"][0]) == (name != "before_union"),
                name + " long",
            )
            require(
                0 < r["permit"] < 0.5
                and (r["permit"] == ref["permit"]) == (name != "before_union"),
                name + " long permit",
            )


def windows(runs, d):
    require(
        set(runs) == {side + i for side in ("old", "new") for i in "ABCD"},
        "Windows coverage",
    )
    for suffixes, lengths in [("AB", [29, 14996, 14996, 29]), ("CD", [29] * 4)]:
        for side in ("old", "new"):
            group = [runs[side + i] for i in suffixes]
            for r in group:
                require(
                    r["ready_s"] > 0
                    and all(valid_sha(v["output_sha256"]) for v in r["requests"]),
                    "run metadata",
                )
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
    require(
        d["short"]["tokens"] == 100011 and d["short"]["seconds"] > 0, "short retrieval"
    )
    require(
        d["kv_cells"] == [16384, 262144] and d["expert_slots"] == [5760, 4107],
        "allocation",
    )
    n = d["near"]
    require(
        n["tokens"] == 261652
        and n["cached"] == 0
        and n["out"] == 27
        and n["seconds"] > 0
        and n["exact"] is True
        and n["done"] is True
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
    for name, expected in load("upgrade-sha256.json").items():
        require(
            hashlib.sha256((root / name).read_bytes()).hexdigest() == expected,
            name + " checksum",
        )
