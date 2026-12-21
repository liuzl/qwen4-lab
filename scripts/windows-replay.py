"""Replay fixed Windows Qwen4 prompts against Strata's pipe or llama.cpp HTTP."""

import argparse
import gzip
import json
import math
import subprocess
import time
import urllib.request
from pathlib import Path
from statistics import median

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "benchmarks/windows-4090-laptop/inputs.json.gz"


def run_http(base, sample, limit):
    payload = dict(
        prompt=sample["text"],
        n_predict=limit,
        temperature=0,
        seed=42,
        cache_prompt=False,
        stream=True,
    )
    req = urllib.request.Request(
        base.rstrip("/") + "/completion",
        json.dumps(payload).encode(),
        {"Content-Type": "application/json"},
    )
    start = time.perf_counter()
    first = None
    timings = None
    with urllib.request.urlopen(req, timeout=1200) as response:
        for line in response:
            if line.startswith(b"data: {"):
                event = json.loads(line[6:])
                if event.get("content") and first is None:
                    first = time.perf_counter() - start
                if event.get("stop"):
                    timings = event["timings"]
    if first is None or timings is None:
        raise RuntimeError("Incomplete HTTP stream")
    return dict(ttft=first, elapsed_s=time.perf_counter() - start, timings=timings)


def read_line(proc):
    line = proc.stdout.readline()
    if not line or line.startswith("ERR"):
        raise RuntimeError(line or "Strata exited; see stderr")
    return line.strip()


def run_pipe(proc, sample, limit):
    ids = ",".join(map(str, sample["ids"]))
    start = time.perf_counter()
    proc.stdin.write(f"GEN {limit} seed=42 {ids}\n")
    proc.stdin.flush()
    first = None
    output = []
    while True:
        line = read_line(proc)
        if line.startswith("T "):
            if first is None:
                first = time.perf_counter() - start
            output.append(int(line[2:]))
        if line.startswith("DONE "):
            if first is None:
                raise RuntimeError("Empty Strata output: " + line)
            elapsed = time.perf_counter() - start
            parts = line.split()
            if (
                len(parts) < 9
                or int(parts[1]) != len(output)
                or int(parts[2]) != len(sample["ids"])
            ):
                raise RuntimeError("DONE token counts disagree")
            return dict(
                ttft=first,
                elapsed_s=elapsed,
                generated=len(output),
                decode_ms=float(parts[4]),
                reused=int(parts[8]),
                raw_done=line,
                output_ids=output,
            )


def summarize(paths):
    groups = {}
    for path in paths:
        raw = path.read_bytes()
        rows = [
            json.loads(line)
            for line in raw.decode(
                "utf-16" if raw.startswith((b"\xff\xfe", b"\xfe\xff")) else "utf-8-sig"
            ).splitlines()
            if line.strip()
        ]
        if len(rows) != 4:
            raise ValueError("Expected four requests per fresh native process")
        first = rows[0]
        order = tuple(r["case"] for r in rows)
        limit = first["limit"]
        if (order, limit) not in [
            (("short", "code", "code", "short"), 192),
            (("short",) * 4, 96),
        ]:
            raise ValueError("Unexpected replay protocol")
        for r in rows:
            if (
                r["input_tokens"] != (29 if r["case"] == "short" else 14996)
                or r["limit"] != limit
                or r["reused"] != 0
                or r["ready_s"] != first["ready_s"]
                or not 0 < r["ttft"] <= r["elapsed_s"]
                or not math.isfinite(r["elapsed_s"])
                or not 0 < r["decode_ms"]
                or not math.isfinite(r["decode_ms"])
                or not 0 < r["generated"] <= limit
                or (limit == 96 and r["generated"] != 96)
            ):
                raise ValueError("Check lengths, prefix reuse, timing and early stops")
        if not 0 < first["ready_s"] or not math.isfinite(first["ready_s"]):
            raise ValueError("Missing startup time")
        groups.setdefault(limit, []).append(rows)
    print(
        "| Limit | Runs | Launch + first answer (s) | Decode 1 | Decode 2 | Decode 3 | Decode 4 |"
    )
    print("|---:|---:|---:|---:|---:|---:|---:|")
    for limit, runs in groups.items():
        first = median(r[0]["ready_s"] + r[0]["elapsed_s"] for r in runs)
        rates = [
            median(1000 * r["generated"] / r["decode_ms"] for r in pos)
            for pos in zip(*runs, strict=True)
        ]
        print(
            f"| {limit} | {len(runs)} | {first:.2f} | "
            + " | ".join(f"{v:.2f}" for v in rates)
            + " |"
        )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument(
        "--summary",
        type=Path,
        nargs="+",
        help="native JSONL files for one engine version",
    )
    group.add_argument("--base", help="llama.cpp loopback URL")
    group.add_argument("--strata", type=Path, help="Strata executable")
    parser.add_argument(
        "--limit", type=int, help="override the maximum generated tokens per request"
    )
    parser.add_argument("--order", default="short,code,tar,code,short")
    parser.add_argument(
        "engine_args", nargs=argparse.REMAINDER, help="after --, pass Strata load flags"
    )
    args = parser.parse_args()
    if args.summary:
        return summarize(args.summary)
    if args.limit is not None and args.limit <= 0:
        parser.error("--limit must be positive")
    with gzip.open(DATA, "rt", encoding="utf-8") as stream:
        samples = json.load(stream)
    order = args.order.split(",")
    if set(order) - samples.keys():
        parser.error("Unknown case in --order")
    proc = None
    try:
        if args.strata:
            flags = args.engine_args
            if flags[:1] == ["--"]:
                flags = flags[1:]
            start = time.perf_counter()
            proc = subprocess.Popen(
                [str(args.strata.resolve()), "--serve", *flags],
                stdin=subprocess.PIPE,
                stdout=subprocess.PIPE,
                text=True,
                encoding="utf-8",
                errors="replace",
            )
            while not read_line(proc).startswith("READY"):
                pass
            ready_s = time.perf_counter() - start
        for case in order:
            sample = samples[case]
            limit = args.limit or (48 if case == "100k" else 192)
            result = (
                run_pipe(proc, sample, limit)
                if proc
                else run_http(args.base, sample, limit)
            )
            if proc:
                result["ready_s"] = ready_s
            print(
                json.dumps(
                    dict(
                        case=case,
                        limit=limit,
                        input_tokens=len(sample["ids"]),
                        **result,
                    )
                ),
                flush=True,
            )
    finally:
        if proc is not None:
            proc.terminate()
            proc.wait()


if __name__ == "__main__":
    main()
