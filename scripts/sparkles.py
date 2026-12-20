"""Offline audit and opt-in synthetic replay. Standard library, Python 3.11+."""

import argparse
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
import math
from pathlib import Path
import statistics
import subprocess
import time
from urllib.error import HTTPError
from urllib.request import Request, urlopen

DATA = Path(__file__).resolve().parents[1] / "benchmarks" / "sparkles-gb10"


def read(name):
    return json.loads((DATA / name).read_text())


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True).encode()).hexdigest()


def audit():
    refs = read("solo.json")
    runs = read("runs.json")
    cases = read("decisions.json")["items"]
    require(
        len(cases) == 12
        and all(x["tokens"] > 0 and len(bytes.fromhex(x["sha"])) == 32 for x in cases),
        "decision references",
    )
    modes = ["serial", "resident", "elastic", "no_yield"]
    require(
        Counter((r["mode"], r["trial"]) for r in runs)
        == Counter((m, t) for m in modes for t in ("mix", "repeat")),
        "missing trial",
    )
    rates = {}
    for m in modes:
        samples = []
        decisions = []
        for r in runs:
            if r["mode"] != m:
                continue
            jobs = r["generation"]
            require(
                [(j["client"], j["turn"]) for j in jobs]
                == [(i, t) for i in range(2) for t in range(7)],
                "missing output",
            )
            require(
                all(j["sha"] == refs[str(j["client"])][j["turn"]] for j in jobs),
                "output drift",
            )
            require((r["dual_samples"] > 0) == (m != "serial"), "overlap")
            require(
                [d["i"] for d in r["decisions"]] == list(range(12)), "missing decision"
            )
            require(math.isfinite(r["seconds"]) and r["seconds"] > 0, "time")
            samples.append(4480 / r["seconds"])
            require(
                sum(d["code"] == 504 for d in r["decisions"])
                == (3 if m == "no_yield" else 0),
                "timeouts per window",
            )
            decisions.extend(r["decisions"])
        require(
            all(
                (d["code"] == 200 and d["exact"] and 0 < d["ms"] < 5000)
                or (m == "no_yield" and d["code"] == 504 and not d["exact"])
                for d in decisions
            ),
            "decision failure",
        )
        passed = sum(d["exact"] for d in decisions)
        require(passed == (18 if m == "no_yield" else 24), "decision count")
        rates[m] = statistics.mean(samples)
        print(
            m,
            [round(x, 2) for x in samples],
            "mean tok/s",
            round(rates[m], 2),
            "decisions",
            passed,
            "/24",
            "max ms",
            max(d["ms"] for d in decisions),
        )
    for a, b in [("serial", "resident"), ("resident", "elastic")]:
        print(a, "to", b, round(100 * (rates[b] / rates[a] - 1), 2), "%")
    obs = read("observations.json")
    require(
        len(obs["order"]) == 4
        and all(
            [r[k] for k in ("route", "emission", "token")] == [218, 229, 283]
            for r in obs["order"]
        ),
        "order",
    )
    mem = obs["memory"]
    print(
        "idle GiB",
        mem["previous_idle_mib"] / 1024,
        "to",
        mem["live_idle_mib"] / 1024,
        "saved GiB",
        (mem["previous_idle_mib"] - mem["live_idle_mib"]) / 1024,
    )


def live(args):
    base = f"http://127.0.0.1:{args.port}"

    def call(route, body=None, budget=60000):
        req = Request(
            base + route,
            None if body is None else json.dumps(body).encode(),
            {"Content-Type": "application/json", "X-Timeout-Ms": str(budget)},
        )
        start = time.monotonic()
        try:
            with urlopen(req, timeout=budget / 1000 + 5) as resp:
                obj = json.load(resp)
                code = resp.status
        except HTTPError as e:
            code = e.code
            e.close()
            obj = {}
        return code, round(1000 * (time.monotonic() - start), 3), obj

    def health():
        code, _, h = call("/health", budget=3000)
        require(code == 200 and h["status"] == "ok", "unhealthy")
        return h

    def gen(i, t):
        prompt = f"{i} {t} " + (
            "Mon Tue Wed Thu Fri Sat Sun" if i else "1 2 3 4 5 6 7 8 9"
        )
        code, ms, obj = call(
            "/v1/completions",
            dict(
                model=args.model,
                prompt=prompt,
                temperature=0,
                seed=42,
                max_tokens=320,
                ignore_eos=True,
            ),
        )
        require(
            code == 200 and obj["usage"]["completion_tokens"] == 320,
            "generation failed or truncated",
        )
        return dict(client=i, turn=t, sha=digest(obj["choices"][0]["text"]), ms=ms)

    suite = read("decisions.json")

    def decision(i):
        case = suite["items"][i]
        code, ms, obj = call(
            "/v1/systemone",
            dict(
                model="clef-2-q4gb10", state=case["state"], questions=suite["questions"]
            ),
            5000,
        )
        exact = (
            code == 200
            and digest(obj["answers"]) == case["sha"]
            and obj["usage"] == dict(input_tokens=case["tokens"], output_tokens=0)
        )
        return dict(i=i, ms=ms, code=code, exact=exact)

    h = health()
    require(
        not any(h.get(k) for k in ("active_slots", "waiting_requests", "clef_pending")),
        "use an idle, dedicated listener",
    )
    if args.action == "order":
        ref = gen(1, 0)["sha"]
        outputs = []
        concurrent = []
        with ThreadPoolExecutor(2) as pool:
            for delay in (5, -5, 250, -250, -250, 250, -5, 5):

                def run(i):
                    time.sleep(max(0, delay if i else -delay) / 1000)
                    return gen(i, 0)

                jobs = [pool.submit(run, i) for i in (0, 1)]
                overlap = False
                while not all(j.done() for j in jobs):
                    overlap |= health()["active_slots"] >= 2
                    time.sleep(0.03)
                concurrent.append(overlap)
                a, b = [j.result() for j in jobs]
                outputs.append(b["sha"])
                print(
                    json.dumps(
                        dict(
                            target_delay_ms=delay,
                            overlap=overlap,
                            target=b["sha"],
                            companion=a["sha"],
                            solo_match=b["sha"] == ref,
                        )
                    )
                )
        require(all(x == ref for x in outputs), "target differs from solo")
        if "greedy_peer_active" in h:
            require(all(concurrent), "peer overlap missing")
        return
    require(h.get("clef_ready"), "Clef-2 required")
    if args.action == "wake":
        require(args.pid and args.pid > 0, "pass --pid of the local server")

        def snapshot():
            h = health()
            raw = subprocess.check_output(
                [
                    "nvidia-smi",
                    "--query-compute-apps=pid,used_memory",
                    "--format=csv,noheader,nounits",
                ],
                text=True,
                timeout=5,
            )
            mib = int(dict(line.split(",") for line in raw.splitlines())[str(args.pid)])
            print(
                json.dumps(dict(state=h["clef_residency"], process_mib=mib)), flush=True
            )
            return h["clef_residency"]

        snapshot()
        deadline = time.monotonic() + args.wait
        while health()["clef_residency"] != "released":
            require(time.monotonic() < deadline, "release timeout")
            time.sleep(0.5)
        require(snapshot() == "released", "unexpected wake")
        result = decision(1)
        print(json.dumps(result))
        require(result["exact"] and snapshot() == "resident", "cold decision failed")
        return

    refs = read("solo.json")

    def stream(i):
        return [gen(i, t) for t in range(7)]

    def scheduled(i):
        time.sleep(max(0, start + 0.25 + 0.75 * i - time.monotonic()))
        return decision(i)

    ok = True
    with ThreadPoolExecutor(16) as pool:
        for trial in ("mix", "repeat"):
            start = time.monotonic()
            clients = [pool.submit(stream, i) for i in (0, 1)]
            ds = [pool.submit(scheduled, i) for i in range(12)]
            dual = 0
            while not all(j.done() for j in clients):
                dual += int(health()["active_slots"] == 2)
                time.sleep(0.03)
            elapsed = time.monotonic() - start
            jobs = sum((j.result() for j in clients), [])
            decisions = [j.result() for j in ds]
            matches = sum(j["sha"] == refs[str(j["client"])][j["turn"]] for j in jobs)
            print(
                json.dumps(
                    dict(
                        trial=trial,
                        seconds=elapsed,
                        tps=4480 / elapsed,
                        dual_samples=dual,
                        matches=matches,
                        generation=jobs,
                        decisions=decisions,
                    )
                ),
                flush=True,
            )
            ok &= matches == 14 and all(
                d["exact"] and d["ms"] < 5000 for d in decisions
            )
            if "greedy_peer_active" in h:
                ok &= dual > 0
    require(ok, "replay diverged, missed overlap or exceeded decision budget")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=["audit", "order", "mixed", "wake"])
    parser.add_argument("--port", type=int, default=8000)
    parser.add_argument("--model", default="qwen4-35b-a3b")
    parser.add_argument("--pid", type=int)
    parser.add_argument("--wait", type=int, default=100)
    args = parser.parse_args()
    if args.action == "audit":
        audit()
    else:
        live(args)
