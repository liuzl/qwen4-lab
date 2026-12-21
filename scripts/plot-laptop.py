"""Draw the original three-request TTFT chart from the published trial rows."""

import json
from pathlib import Path
import plot_sparkles as g

folder = Path(__file__).resolve().parents[1] / "benchmarks/windows-4090-laptop"
runs = json.loads((folder / "results.json").read_text())
g.OUT = folder
g.rect(0, 0, 1680, 980, g.paper)
g.text(82, 100, "How long until the first token?", 60, g.ink, True)
g.text(
    82,
    170,
    "Qwen4-35B-A3B   /   RTX 4090 Laptop GPU   /   14,996 tokens per code prompt",
    34,
    g.muted,
)
for seconds in (0, 10, 20, 30):
    x = 375 + seconds * 29
    g.line(x, 275, x, 750)
    g.text(x, 788, seconds, 27, g.muted, anchor="middle")
for j, label in enumerate(("First zipfile", "First tarfile", "Reread zipfile")):
    g.text(345, 355 + j * 166, label, 33, g.ink, anchor="end")
for i, (run, engine, color) in enumerate(
    [("ab2-llama", "llama.cpp", g.blue), ("ab2-on1", "Strata + MTP", g.green)]
):
    g.rect(375 + i * 330, 219, 51, 20, color, 4)
    g.text(450 + i * 330, 240, engine, 32, g.ink, True)
    for j, row in enumerate(runs[run][1:4]):
        y = 294 + i * 56 + j * 166
        width = 29 * row["ttft"]
        g.rect(375, y, width, 46, color, 5)
        g.text(394 + width, y + 35, f"{row['ttft']:.1f} s", 32, g.ink, True)
g.text(990, 840, "Seconds after request submission", 31, g.ink, anchor="middle")
g.text(
    82,
    900,
    "Single stream after model load. Both engines reported zero reused prompt tokens.",
    29,
    g.ink,
)
g.text(
    82,
    947,
    "llama.cpp used loopback HTTP including tokenization. Strata used prepared IDs on a native pipe.",
    28,
    g.muted,
)
g.save("first-token", 1680, 980)
