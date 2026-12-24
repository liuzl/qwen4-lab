"""Python 3.11+. Recompute the reported estimates from the public rows."""

import csv
import hashlib
from pathlib import Path
from statistics import median

root = Path(__file__).parent


def need(ok, why):
    if not ok:
        raise ValueError(why)


def load(name):
    with (root / name).open() as f:
        return [
            {
                k: (v if k == "arm" else float(v) if k == "first_text_ms" else int(v))
                for k, v in row.items()
            }
            for row in csv.DictReader(f)
        ]


def check():
    for line in (root / "SHA256SUMS").read_text().splitlines():
        digest, name = line.split()
        need(hashlib.sha256((root / name).read_bytes()).hexdigest() == digest, name)
    rows = load("branches.csv")
    t = {(r["arm"], r["case"], r["turn"]): r for r in rows}
    expected = {
        (a, i, j)
        for a in ("base", "mix", "k1", "page")
        for i in range(1, 8)
        for j in range(3)
    }
    expected.update((a, 8, j) for a in ("on", "off") for j in range(3))
    need(len(rows) == len(t) and set(t) == expected, "schedule")
    for r in rows:
        need(
            0 <= r["resumed"] <= r["kv_match"] <= r["input_tokens"]
            and r["first_text_ms"] > 0,
            "accounting",
        )
        if not r["turn"]:
            need(r["kv_match"] == 0, "cold hit")
    for i in range(1, 8):
        a, b = t["base", i, 1], t["mix", i, 1]
        need(
            a["kv_match"]
            == b["kv_match"]
            == t["mix", i, 2]["resumed"]
            == t["base", i, 2]["resumed"],
            "match",
        )
        need(a["lazy"] == a["materialized"] == b["materialized"] == 1, "junction")
        need(
            t["mix", i, 0]["state_delta_bytes"] - t["base", i, 0]["state_delta_bytes"]
            == 20709376,
            "state size",
        )
        print(
            i,
            a["input_tokens"],
            a["kv_match"],
            a["resumed"],
            b["resumed"],
            a["first_text_ms"],
            b["first_text_ms"],
        )
    for j in range(3):
        print(
            "turn",
            j,
            "paired median reduction (%)",
            round(
                median(
                    100
                    * (
                        1
                        - t["mix", i, j]["first_text_ms"]
                        / t["base", i, j]["first_text_ms"]
                    )
                    for i in range(1, 8)
                ),
                2,
            ),
        )
    for a in ["off", "on"]:
        print(a, t[a, 8, 1])
    rotation = load("rotation.csv")
    need(len(rotation) == 252, "rotation size")
    for arm in ("pressure", "full", "control"):
        block = [r for r in rotation if r["arm"] == arm]
        for phase in range(4):
            part = [r for r in block if r["phase"] == phase]
            need(
                sorted(r["session"] for r in part)
                == list(range(12 if phase == 3 else 24)),
                "session IDs",
            )
            need(
                all(
                    0 <= r["resumed"] <= r["kv_match"] and (phase or not r["kv_match"])
                    for r in part
                ),
                "isolation",
            )
            print(
                arm,
                phase,
                "resumed",
                sum(r["resumed"] > 0 for r in part),
                "median ms",
                round(median(r["first_text_ms"] for r in part), 2),
                "state MiB",
                part[-1]["state_bytes"] / 2**20,
            )


if __name__ == "__main__":
    check()
