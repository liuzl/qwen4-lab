"""Recompute the GB10 upgrade measurements without a GPU or a running server."""

import json
from pathlib import Path

DATA = Path(__file__).resolve().parents[2] / "benchmarks/sparkles-gb10/upgrade"
BUILDS = ("base", "next", "lean", "deferred")
QUESTIONS = "1023 1024 1025 3586 4095 4096 4097 8191 8192 8193 16384 zh code en".split()


def check(ok, label):
    if not ok:
        raise ValueError(label)


def obj(name):
    return json.loads((DATA / name).read_text())


def records(name):
    return list(map(json.loads, (DATA / (name + ".jsonl")).read_text().splitlines()))


def mixed(rows):
    expected = obj("../solo.json")
    signatures = [(i, j, h) for i in (0, 1) for j, h in enumerate(expected[str(i)])]
    check(
        [r["kind"] for r in rows]
        == ["ready"] + 3 * ["long"] + 2 * ["solo"] + 2 * ["idle", "mixed", "end"],
        "mix shape",
    )
    check(
        all(
            r["usage"]["prompt_tokens"] == 3586
            and r["usage"]["completion_tokens"] == 1
            and r["usage"]["prompt_tokens_details"]["cached_tokens"] == 0
            for r in rows[1:4]
        ),
        "long input",
    )
    for group in (rows[4:6], rows[7:8], rows[10:11]):
        check(
            [(r["i"], r["t"], r["sha"]) for a in group for r in a["results"]]
            == signatures,
            "320-token digest",
        )
    latencies = []
    rates = []
    for i in (7, 10):
        before, run, after = rows[i - 1 : i + 2]
        check(
            before["state"] == "released"
            and run["dual"] > 0
            and after["peer"] > before["peer"],
            "cold overlap",
        )
        check([d["i"] for d in run["decisions"]] == list(range(12)), "decision IDs")
        for d in run["decisions"]:
            check(
                d["code"] == 200 and d["exact"] is True and 0 < d["ms"] <= 5000,
                "deadline or answer",
            )
            latencies.append(d["ms"])
        check(run["seconds"] > 0, "window length")
        rates.append(round(4480 / run["seconds"], 2))
    return dict(
        idle=rows[6]["mib"],
        ready=rows[0]["mib"],
        rates=rates,
        tps=8960 / (rows[7]["seconds"] + rows[10]["seconds"]),
        slowest=max(latencies),
    )


def ledger():
    trace = {}
    for line in (DATA / "profile.txt").read_text().splitlines():
        build, width, phase, mib = line.split()
        trace.setdefault((build.split(".")[0], width), {})[phase] = int(mib)
    growth = []
    for width in ("32", "2"):
        a, b = [trace[k, width] for k in ("base", "lean")]
        check(
            list(a)
            == list(b)
            == "entry start decode draft greedy sampled batched suffix mtp".split(),
            "trace",
        )
        growth.append((b["mtp"] - b["entry"]) - (a["mtp"] - a["entry"]))
    m = obj("memory.json")
    extra = m["lean"]["ready"] - m["base"]["ready"]
    delta = obj("allocations.json")["allocation_delta_bytes"]
    transposes = sum(v for k, v in delta.items() if k.endswith("d_nvfp4_wsf_T_pool"))
    pruned = sum(
        int(line.split()[1]) for line in (DATA / "pruned.txt").read_text().splitlines()
    )
    q2 = 248320 * (2048 // 4 + 2048 // 8)
    tracked = (sum(delta.values()) - transposes - pruned - q2) / 2**20
    residual = extra - sum(growth) - tracked
    check(abs(residual) < 2, "unreconciled memory")
    return dict(
        primary=growth[0],
        peer=growth[1],
        allocations=tracked,
        residual=residual,
        extra=extra,
        saved=m["lean"]["ready"] - m["deferred"]["ready"],
        peer_batch=b["batched"] - b["sampled"],
    )


def scores():
    data = obj("scores.json")
    result = []
    for key in ("base", "next", "compat", "legacy", "legacy32"):
        rows = data[key]
        check([r["i"] for r in rows] == [0, 1, 2, 2, 0, 1, 1, 2, 0], "probe order")
        for r in rows:
            check(
                r["usage"]["prompt_tokens"] == 3586
                and r["usage"]["prompt_tokens_details"]["cached_tokens"] == 0,
                "cache hit",
            )
            check(
                r == rows[r["i"]]
                and len(r["top"]) == 5
                and r["top"][0][0] == r["chosen"],
                "unstable rank",
            )
        result.append([r["chosen"] for r in rows[:3]])
    check(data["base"] == data["legacy32"], "top five mismatch")
    return result


def signature(r):
    return r["n"], r["out"], r["sha"]


def wide(rows):
    check(len(rows) == 46, "wide length")
    refs = {r["key"]: signature(r) for r in records("base")[:28:2]}
    cold, hot, groups = rows[:28:2], rows[1:28:2], rows[28:]
    check(
        [r["key"] for r in cold] == QUESTIONS == [r["key"] for r in hot], "prompt IDs"
    )
    check(all(r["kind"] == "cold" and r["cached"] == 0 for r in cold), "cold")
    check(
        all(r["kind"] == "hot" for r in hot)
        and all(r["n"] == int(r["key"]) for r in cold[:11]),
        "boundary",
    )
    jobs = cold + hot
    for g in groups:
        check(
            g["kind"] == "burst" and [r["key"] for r in g["results"]] == g["keys"],
            "burst",
        )
        jobs.extend(g["results"])
    check(
        len(jobs) == 68
        and all(r["out"] == 64 and signature(r) == refs[r["key"]] for r in jobs),
        "64-token digest",
    )
    hits = [r for r in jobs if r["cached"] > 0]
    check(set(r["key"] for r in hits) == set(QUESTIONS), "cache coverage")
    return dict(
        hits=len(hits),
        immediate=sum(r["cached"] > 0 for r in hot),
        observed=sum(g["overlap"] > 0 for g in groups),
    )


def overlap(rows):
    refs = {r["key"]: signature(r) for r in records("base-long") if r["kind"] == "solo"}
    check(len(rows) == 15 and len(refs) == 6, "overlap coverage")
    for i, (x, y) in enumerate((("zh", "code"), ("8192", "en"), ("4097", "8191"))):
        chunk = rows[i * 5 : i * 5 + 5]
        check(
            [r["kind"] for r in chunk] == ["solo", "solo", "pair", "pair", "pair"],
            "shape",
        )
        check([r["key"] for r in chunk[:2]] == [x, y], "solo order")
        for pair, order in zip(chunk[2:], ([x, y], [y, x], [x, x])):
            check(
                pair["peer"] == 1
                and pair["overlap"] > 0
                and [r["key"] for r in pair["results"]] == order,
                "overlap",
            )
        for r in chunk[:2] + [v for pair in chunk[2:] for v in pair["results"]]:
            check(
                r["out"] == 256 and signature(r) == refs[r["key"]], "256-token digest"
            )
    return 9


if __name__ == "__main__":
    print("memory", ledger())
    print("first tokens", scores())
    results = {k: mixed(records(k + "-mix")) for k in (*BUILDS, "early-base")}
    for k, r in results.items():
        print(k, r)
    for k in ("base", "lean", "deferred"):
        print(k, wide(records(k)))
    for k in ("base", "deferred"):
        print(k, "overlapping pairs", overlap(records(k + "-long")))
    print(
        "pooled change %.2f%%"
        % (100 * (results["deferred"]["tps"] / results["base"]["tps"] - 1))
    )
