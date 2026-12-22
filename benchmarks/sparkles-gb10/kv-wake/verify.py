"""Cross-check API token usage against independent scheduler counter deltas."""
import csv
from pathlib import Path


def require(ok, message):
    if not ok:
        raise ValueError(message)


def audit(rows, chat):
    prompts = ["first_turn"] if chat else ["seed", "control"]
    prompts += ["second_turn"] if chat else ["asleep", "awake", "extend"]
    phases = ["initial", "before_" + prompts[0]]
    if not chat:
        phases.append("before_control")
    phases += ["warm", "before_sleep"]
    if not chat:
        phases += ["before_asleep"]
    phases += ["before_wake", "before_" + prompts[-1 if chat else -2]]
    if not chat:
        phases.append("before_extend")
    phases.append("end")
    require([r["phase"] for r in rows] == phases, "missing or reordered snapshot")
    times = {r["phase"]: int(r["ms_since_start"]) for r in rows}
    require(times["before_wake"] - times["before_sleep"] >= 60000, "idle window")
    counters = list(rows[0])[7:]
    require(all(int(rows[0][k]) == 0 for k in counters), "baseline")
    require(rows[0]["clef"] == ("released" if chat else "resident"), "initial")
    for prev, row in zip(rows, rows[1:]):
        phase = row["phase"]
        expected = "released" if phase in ("before_asleep", "before_wake") else "resident"
        require(row["clef"] == expected and times[phase] > times[prev["phase"]], phase)
        delta = {k: int(row[k])-int(prev[k]) for k in counters}
        require(delta["greedy_peer_requests"] == delta["kv_disk_hits"] == 0, phase)
        if not row["prompt"]:
            require(not any(delta.values()) and not row["cached"], phase)
            continue
        name = prev["phase"].removeprefix("before_")
        require(prompts and name == prompts.pop(0), phase)
        n, cached = int(row["prompt"]), int(row["cached"])
        require(0 <= cached < n and delta["total_requests"] == 1, name)
        require(delta["total_cached_tokens"] == cached, name)
        require(delta["total_prefill_tokens"] == n - cached, name)
        require(delta["prefix_cache_hits"] == int(cached > 0), name)
        if chat:
            require(row["correct"] == "1", name)
        if name == "second_turn":
            require(delta["slot_affinity_hits"] == 1 and (n, cached) == (1098, 1077), name)
        if name in ("control", "asleep", "awake"):
            require(n == 1036 and cached == (n-48)//16*16, name)
        print(f"{name:12} input {n}  cached {cached:4}  prefill {n-cached:4}")
    require(not prompts, "missing requests")


if __name__ == "__main__":
    with Path(__file__).with_name("windows.csv").open(newline="") as src:
        data = list(csv.DictReader(src))
    require({r["run"] for r in data} == {"repeat", "chat"}, "unexpected runs")
    for run in ("repeat", "chat"):
        audit([r for r in data if r["run"] == run], run == "chat")
