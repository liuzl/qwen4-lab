"""Offline analysis of four independent measurement tables, Python 3.11+."""

from pathlib import Path
import csv
import hashlib
import math
from statistics import median

ROOT = Path(__file__).resolve().parent


def need(v, msg):
    if not v:
        raise ValueError(msg)


def read(stem):
    with (ROOT / (stem + ".csv")).open() as f:
        return list(csv.DictReader(f))


def phases(row):
    r = {k: float(v) for k, v in row.items()}
    need(all(math.isfinite(v) and v >= 0 for v in r.values()), "nonfinite or negative")
    need(r["pieces"] == 1 and r["elapsed_ms"] > 0, "capture")
    need(
        r["pwrite_ms"] + r["finite_ms"] <= r["export_ms"] <= r["submit_to_done_ms"],
        "nested export",
    )
    file = (
        r["create_ms"]
        + r["export_ms"]
        - r["finite_ms"]
        + r["read_ms"]
        + r["cleanup_ms"]
    )
    head = r["wrap_ms"] + r["graph_ms"] + r["finish_ms"]
    need(
        r["create_ms"] + r["submit_to_done_ms"] + r["read_ms"] + r["cleanup_ms"] + head
        <= r["elapsed_ms"],
        "overlap",
    )
    return dict(
        file=file,
        head=head,
        total=r["elapsed_ms"],
        pct=100 * (file + head) / r["elapsed_ms"],
        head_pct=100 * head / r["elapsed_ms"],
        gpu=r["gpu_span_ms"],
        wait=r["host_wait_ms"],
        graph=r["graph_ms"],
        finish=r["finish_ms"],
    )


def groups(rows):
    need(
        [(int(r["cache_gib"]), int(r["case"])) for r in rows]
        == [(c, i) for c in [2, 4] for i in range(72)],
        "case order",
    )
    need(
        [r["tokens"] for r in rows[:72]] == [r["tokens"] for r in rows[72:]],
        "length drift",
    )
    g = {}
    for r in rows:
        short = int(r["case"]) < 64
        lo, hi = (301, 336) if short else (902, 912)
        need(lo <= int(r["tokens"]) <= hi, "unexpected input")
        g.setdefault((int(r["cache_gib"]), "short" if short else "long"), []).append(
            phases(r)
        )
    return g


def transfer(rows):
    need(
        [(int(r["rows"]), int(r["rows_per_write"]), int(r["trial"])) for r in rows]
        == [
            (n, s, i) for n in (128, 512, 1024, 4096) for s in (n, 1) for i in range(11)
        ],
        "transfer schedule",
    )
    return {
        s: median(
            float(r["total_ms"])
            for r in rows
            if int(r["rows"]) == 4096 and int(r["rows_per_write"]) == s
        )
        for s in [1, 4096]
    }


def timing(rows):
    schedule = {
        "walk": ["ABDC", "BCAD", "CDBA", "DACB"],
        "tile": ["ANS", "NSA", "SAN", "SNA", "NAS", "ASN"],
    }
    need(
        [(r["experiment"], int(r["round"]), r["input"], r["arm"]) for r in rows]
        == [
            (e, i, k, a)
            for e, orders in schedule.items()
            for i, order in enumerate(orders)
            for k in ["code", "zh"]
            for a in order
        ],
        "schedule",
    )
    base = {}
    for r in rows:
        need(
            int(r["cached"]) == 0
            and int(r["output_tokens"]) == 96
            and int(r["tokens"]) == {"code": 2273, "zh": 2125}[r["input"]],
            "workload",
        )
        if r["arm"] == "A":
            base[r["experiment"], r["round"], r["input"]] = float(r["first_text_ms"])
    result = {}
    for r in rows:
        if r["arm"] == "A":
            continue
        ref = base[r["experiment"], r["round"], r["input"]]
        result.setdefault((r["arm"], r["input"]), []).append(
            100 * (1 - float(r["first_text_ms"]) / ref)
        )
    return {k: round(median(v), 2) for k, v in result.items()}


def report():
    for line in (ROOT / "SHA256SUMS").read_text().splitlines():
        digest, name = line.split()
        need(hashlib.sha256((ROOT / name).read_bytes()).hexdigest() == digest, name)
    print("4096 rows, ms", transfer(read("transfer")))
    for key, data in groups(read("requests")).items():
        print(
            key,
            len(data),
            {k: round(median(r[k] for r in data), 4) for k in data[0]},
            "max %",
            round(max(r["pct"] for r in data), 3),
        )
    gpu = {r["pipeline"]: float(r["gpu_ms"]) for r in read("kernels")}
    total = sum(gpu.values())
    need(len(gpu) == 48 and math.isclose(total, 1307.788, abs_tol=0.01), "profile")
    print(
        "Q8_0 and expert matrices (%)",
        *[
            round(100 * t / total, 2)
            for t in (
                gpu["gguf_prefill_q80_a"],
                sum(v for k, v in gpu.items() if k.startswith("moe_expert_")),
            )
        ],
    )
    print("paired first-text reduction %", timing(read("timing")))


if __name__ == "__main__":
    report()
