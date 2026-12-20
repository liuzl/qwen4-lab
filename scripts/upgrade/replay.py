"""Optional HTTP replay for a dedicated local instance. No service management."""

import argparse
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
import subprocess
import time
from urllib.error import HTTPError
from urllib.request import Request, urlopen
from audit import DATA, check
import audit

GEN = "qwen4-35b-a3b"


observed = []


def emit(kind, **fields):
    row = dict(kind=kind, **fields)
    observed.append(row)
    print(json.dumps(row), flush=True)


def digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True).encode()).hexdigest()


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
    check(code == 200 and h["status"] == "ok", "unhealthy")
    return h


def gen(i, t):
    prompt = f"{i} {t} " + ("Mon Tue Wed Thu Fri Sat Sun" if i else "1 2 3 4 5 6 7 8 9")
    code, ms, obj = call(
        "/v1/completions",
        dict(
            model=GEN,
            prompt=prompt,
            temperature=0,
            seed=42,
            max_tokens=320,
            ignore_eos=True,
        ),
    )
    check(
        code == 200 and obj["usage"]["completion_tokens"] == 320,
        "generation failed or truncated",
    )
    return dict(i=i, t=t, sha=digest(obj["choices"][0]["text"]), ms=ms)


suite = json.loads((DATA.parent / "decisions.json").read_text())


def decision(i):
    case = suite["items"][i]
    code, ms, obj = call(
        "/v1/systemone",
        dict(model="clef-2-q4gb10", state=case["state"], questions=suite["questions"]),
        5000,
    )
    exact = (
        code == 200
        and digest(obj["answers"]) == case["sha"]
        and obj["usage"] == dict(input_tokens=case["tokens"], output_tokens=0)
    )
    return dict(i=i, ms=ms, code=code, exact=exact)


def mixed(pid):
    def memory(label):
        h = health()
        check(
            h["ple_disk"]
            and h["clef_vision"]
            and h["dflash2"]
            and "greedy_peer_requests" in h
            and h["max_ctx"] == 1048576,
            "settings",
        )
        rows = subprocess.check_output(
            [
                "nvidia-smi",
                "--query-compute-apps=pid,used_memory",
                "--format=csv,noheader,nounits",
            ],
            text=True,
        )
        mib = int(dict(s.split(",") for s in rows.splitlines())[pid])
        emit(label, mib=mib, state=h["clef_residency"], peer=h["greedy_peer_requests"])

    def decide(i):
        time.sleep(max(0, start + 0.25 + 0.75 * i - time.monotonic()))
        return decision(i)

    def client(i):
        return [gen(i, t) for t in range(7)]

    memory("ready")
    for i in range(3):
        prompt = f"{i+3} " + "Mon Tue Wed Thu Fri Sat Sun " * 512
        code, ms, obj = call(
            "/v1/completions",
            dict(model=GEN, prompt=prompt, max_tokens=1, temperature=0),
        )
        check(code == 200 and obj["usage"]["completion_tokens"] == 1, "long")
        emit("long", ms=ms, usage=obj["usage"], sha=digest(obj["choices"][0]["text"]))
    for i in (0, 1):
        emit("solo", results=client(i))
    with ThreadPoolExecutor(16) as pool:
        for _ in range(2):
            for attempt in range(1000):
                if health()["clef_residency"] == "released":
                    break
                time.sleep(0.1)
            else:
                raise RuntimeError("release timeout")
            memory("idle")
            start = time.monotonic()
            clients = [pool.submit(client, i) for i in range(2)]
            decisions = [pool.submit(decide, i) for i in range(12)]
            simultaneous = 0
            while not all(j.done() for j in clients):
                simultaneous += int(health()["active_slots"] == 2)
                time.sleep(0.03)
            seconds = round(time.monotonic() - start, 4)
            emit(
                "mixed",
                seconds=seconds,
                dual=simultaneous,
                results=[item for j in clients for item in j.result()],
                decisions=[j.result() for j in decisions],
            )
            memory("end")


def prompts():
    cases = {}
    for i, n in enumerate(
        (1023, 1024, 1025, 3586, 4095, 4096, 4097, 8191, 8192, 8193, 16384)
    ):
        words = "Mon Tue Wed Thu Fri Sat Sun".split()
        cases[str(n)] = chr(65 + i) + "".join(
            " " + words[(j + i) % 7] for j in range(n - 1)
        )
    cases["zh"] = (
        "仓库交接记录。\n"
        + "".join(f"第{i}批：货架{i%17}，收到{(i*73)%251}件。\n" for i in range(220))
        + "请用表格列出第101到110批的货架和件数。"
    )
    cases["code"] = (
        "# Python\n"
        + "".join(
            f"def f{i}(x): return (x * {i+1} + {i%7}) % 113\n" for i in range(210)
        )
        + "# Implement the next five functions using the same pattern.\n"
    )
    cases["en"] = (
        "Audit ledger.\n"
        + "".join(
            f"Ticket {i}: site {i%11}, items {(i*13)%311}, status {'pending' if i%5 else 'closed'}.\n"
            for i in range(330)
        )
        + "List the five closed tickets immediately preceding ticket 200 with item counts."
    )
    return cases


def wide():
    cases = prompts()
    h = health()
    check(
        h["ple_disk"]
        and h["dflash2"]
        and h["clef_vision"]
        and h["greedy_peer_requests"] == 0
        and h["max_ctx"] == 1048576,
        "settings",
    )

    def request(key, delay=0):
        time.sleep(delay / 1000)
        code, ms, obj = call(
            "/v1/completions",
            dict(
                model=GEN,
                prompt=cases[key],
                temperature=0,
                seed=42,
                max_tokens=64,
                ignore_eos=True,
            ),
        )
        check(code == 200, (key, code))
        u, choice = obj["usage"], obj["choices"][0]
        return dict(
            key=key,
            ms=ms,
            n=u["prompt_tokens"],
            cached=u["prompt_tokens_details"]["cached_tokens"],
            out=u["completion_tokens"],
            sha=digest(choice["text"]),
            finish=choice["finish_reason"],
        )

    for key in cases:
        for mode in ("cold", "hot"):
            emit(mode, **request(key))
    with ThreadPoolExecutor(4) as pool:

        def burst(keys, delays):
            before = health()["greedy_peer_requests"]
            t = time.monotonic()
            jobs = [pool.submit(request, k, d) for k, d in zip(keys, delays)]
            overlap = queue = 0
            while not all(j.done() for j in jobs):
                h = health()
                overlap += int(h["active_slots"] == 2 and h["greedy_peer_active"] == 1)
                queue = max(queue, h["waiting_requests"])
                time.sleep(0.015)
            emit(
                "burst",
                keys=keys,
                delays=delays,
                overlap=overlap,
                queue=queue,
                seconds=round(time.monotonic() - t, 4),
                peer=health()["greedy_peer_requests"] - before,
                results=[j.result() for j in jobs],
            )

        for a, b in (
            ("1023", "1024"),
            ("1025", "3586"),
            ("4095", "4096"),
            ("4097", "8191"),
            ("8192", "8193"),
            ("zh", "code"),
            ("en", "16384"),
        ):
            burst([a, b], [0, 5])
            burst([b, a], [0, 125])
        burst(["zh", "zh"], [0, 0])
        burst(["4096", "4096"], [0, 20])
        burst(["1023", "zh", "4097", "code"], [0, 5, 20, 50])
        burst(["code", "4097", "zh", "1023"], [0, 5, 20, 50])
    h = health()
    check(
        not any(h[k] for k in ("active_slots", "waiting_requests", "clef_pending")),
        "drain",
    )


def overlap():
    texts = prompts()

    def request(key):
        code, ms, obj = call(
            "/v1/completions",
            dict(
                model=GEN,
                prompt=texts[key],
                temperature=0,
                seed=42,
                max_tokens=256,
                ignore_eos=True,
            ),
        )
        check(code == 200, (key, code))
        u = obj["usage"]
        return dict(
            key=key,
            ms=ms,
            n=u["prompt_tokens"],
            out=u["completion_tokens"],
            cached=u["prompt_tokens_details"]["cached_tokens"],
            sha=digest(obj["choices"][0]["text"]),
        )

    with ThreadPoolExecutor(2) as pool:
        for x, y in (("zh", "code"), ("8192", "en"), ("4097", "8191")):
            for k in (x, y):
                emit("solo", **request(k))
            for a, b in ((x, y), (y, x), (x, x)):
                before = health()["greedy_peer_requests"]
                first = pool.submit(request, a)
                until = time.monotonic() + 4
                while not first.done() and time.monotonic() < until:
                    if health()["active_slots"] == 1:
                        break
                    time.sleep(0.005)
                second = pool.submit(request, b)
                overlap = 0
                while not (first.done() and second.done()):
                    state = health()
                    overlap += int(
                        state["active_slots"] == 2 and state["greedy_peer_active"] == 1
                    )
                    time.sleep(0.01)
                emit(
                    "pair",
                    overlap=overlap,
                    peer=health()["greedy_peer_requests"] - before,
                    results=[first.result(), second.result()],
                )


def scores():
    for order in ((0, 1, 2), (2, 0, 1), (1, 2, 0)):
        for i in order:
            prompt = f"{i+3} " + "Mon Tue Wed Thu Fri Sat Sun " * 512
            code, _, obj = call(
                "/v1/completions",
                dict(model=GEN, prompt=prompt, max_tokens=1, temperature=0),
            )
            check(code == 200, "HTTP")
            u = obj["usage"]
            emit("sample", i=i, usage=u, sha=digest(obj["choices"][0]["text"]))
    for _ in range(65):
        if health()["clef_residency"] == "released":
            return
        time.sleep(0.1)
    raise RuntimeError("release")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=["mixed", "wide", "overlap", "scores"])
    parser.add_argument("--port", type=int, default=8000)
    parser.add_argument("--pid", type=int)
    args = parser.parse_args()
    base = f"http://127.0.0.1:{args.port}"
    h = health()
    check(
        h.get("clef_ready")
        and not any(h[k] for k in ("active_slots", "waiting_requests", "clef_pending")),
        "dedicated idle instance required",
    )
    if args.action == "mixed":
        check(args.pid and args.pid > 0, "provide --pid")
        mixed(str(args.pid))
        audit.mixed(observed)
    else:
        {"wide": wide, "overlap": overlap, "scores": scores}[args.action]()

        if args.action == "wide":
            audit.wide(observed)
        elif args.action == "overlap":
            audit.overlap(observed)
        else:
            check(
                len(observed) == 9
                and all(
                    r["usage"]["prompt_tokens_details"]["cached_tokens"] == 0
                    for r in observed
                ),
                "prefix hit in score probe",
            )
