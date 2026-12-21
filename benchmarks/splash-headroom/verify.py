"""Recompute the two-minute headroom comparison offline."""
import csv
from pathlib import Path

with Path(__file__).with_name("samples.csv").open(newline="") as src:
    rows = list(csv.DictReader(src))


def check(condition, message):
    if not condition:
        raise ValueError(message)


def values(field):
    return [int(r[field]) for r in rows]


check(values("second") == list(range(121)), "expected one sample per second")
check(all(r["pressure"] == "warning" and r["active"] == "1" for r in rows),
      "pressure or active count changed")
gib = 2**30
for key, expected in [("engine_bytes", ("15.30", "15.84")),
                      ("host_bytes", ("5.69", "6.70"))]:
    data = values(key)
    span = tuple(f"{n / gib:.2f}" for n in (min(data), max(data)))
    print(key, *span, "GiB")
    check(span == expected, key)
check(all(h < 8 * gib < e for h, e in zip(values("host_bytes"), values("engine_bytes"))),
      "8 GiB comparison")
for key, expected in [("denied_delta", 120), ("failed_delta", 0)]:
    data = values(key)
    check(data[0] == 0 and data == sorted(data) and data[-1] == expected, key)
    print(key, data[-1])
