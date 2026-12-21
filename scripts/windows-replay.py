"""Replay fixed Windows Qwen4 prompts against Strata's pipe or llama.cpp HTTP."""
import argparse
import gzip
import json
from pathlib import Path
import subprocess
import time
import urllib.request

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "benchmarks/windows-4090-laptop/inputs.json.gz"


def run_http(base, sample, limit):
    payload = dict(prompt=sample["text"], n_predict=limit, temperature=0, seed=42,
                   cache_prompt=False, stream=True)
    req = urllib.request.Request(base.rstrip("/") + "/completion", json.dumps(payload).encode(),
                                 {"Content-Type": "application/json"})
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
    return dict(ttft=first, timings=timings)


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
            return dict(ttft=first, raw_done=line, output_ids=output)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--base", help="llama.cpp loopback URL")
    group.add_argument("--strata", type=Path, help="Strata executable")
    parser.add_argument("--limit", type=int, help="override the maximum generated tokens per request")
    parser.add_argument("--order", default="short,code,tar,code,short")
    parser.add_argument("engine_args", nargs=argparse.REMAINDER, help="after --, pass Strata load flags")
    args = parser.parse_args()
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
            proc = subprocess.Popen([str(args.strata.resolve()), "--serve", *flags],
                                    stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                    text=True, encoding="utf-8", errors="replace")
            while not read_line(proc).startswith("READY"):
                pass
        for case in order:
            sample = samples[case]
            limit = args.limit or (48 if case == "100k" else 192)
            result = run_pipe(proc, sample, limit) if proc else run_http(args.base, sample, limit)
            print(json.dumps(dict(case=case, input_tokens=len(sample["ids"]), **result)), flush=True)
    finally:
        if proc is not None:
            proc.terminate()
            proc.wait()


if __name__ == "__main__":
    main()
