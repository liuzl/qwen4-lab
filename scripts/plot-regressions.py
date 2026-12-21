"""Render the bilingual figures using rsvg-convert and a CJK font."""

import json
import subprocess
from html import escape
from pathlib import Path

root = Path(__file__).resolve().parents[1] / "benchmarks"
s = root / "splash-numerical-drift"
w = root / "strata-laptop-256k"
a = json.loads((s / "comparison.json").read_text())
b = json.loads((w / "retrieval.json").read_text())
navy = "#0B2832"
paper = "#F8F6EE"
ink = "#132F36"
teal = "#00796B"
red = "#C44B32"
blue = "#3458A1"
muted = "#4E666B"
grid = "#D9E0D9"


def rect(x, y, w, h, c, r=0):
    v.append(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" fill="{c}" rx="{r}"/>')


def txt(x, y, value, size, c=ink, bold=False, anchor="start"):
    v.append(
        f'<text x="{x}" y="{y}" fill="{c}" font-family="Helvetica Neue,Hiragino Sans GB,Noto Sans CJK SC,DejaVu Sans,sans-serif" font-size="{size}" font-weight="{700 if bold else 400}" text-anchor="{anchor}">{escape(str(value))}</text>'
    )


def start(title, deck, tag):
    v.clear()
    rect(0, 0, 1400, 820, paper)
    rect(0, 0, 1400, 14, teal)
    txt(62, 71, "QWEN4 LAB     /     " + tag, 25, teal, True)
    txt(1338, 71, "21 DEC 2026", 24, muted, False, "end")
    txt(60, 153, title, 57, ink, True)
    txt(62, 205, deck, 30, muted)


def end(path, foot):
    rect(0, 738, 1400, 82, navy)
    txt(62, 790, foot, 26, paper)
    svg = (
        '<svg xmlns="http://www.w3.org/2000/svg" width="1400" height="820" viewBox="0 0 1400 820">'
        + "".join(v)
        + "</svg>"
    )
    path.with_name(path.name + ("-zh" if zh else "") + ".svg").write_text(svg + "\n", encoding="utf-8")
    subprocess.run(
        [
            "rsvg-convert",
            "-o",
            str(path.with_name(path.name + ("-zh" if zh else "") + ".png")),
        ],
        input=svg.encode(),
        check=True,
    )


v = []
for zh in (False, True):

    def t(en, cn):
        return cn if zh else en

    start(
        t("Which changes restored the decisions?", "哪些改动恢复了旧版决策？"),
        t(
            "Cases that differed from 1.8.2 in action or permission, out of 64",
            "64 道题中，动作或许可与 1.8.2 不同的题数",
        ),
        "SPLASH   •   M3 MAX",
    )
    labels = t(
        [
            "1.9.0 candidate",
            "Old RoPE only",
            "Sequential GDN only",
            "RoPE + GDN",
            "Both + 128-row cutoff",
            "All three + 16-token steps",
        ],
        [
            "1.9.0 候选版",
            "仅旧版 RoPE",
            "仅逐行 GDN",
            "旧版 RoPE + 逐行 GDN",
            "再恢复 128 行边界",
            "再恢复 16 token 步长",
        ],
    )
    for j, k in enumerate(
        ["candidate", "rope", "scan", "both", "projection", "step16"]
    ):
        y = 264 + j * 77
        d = a[k]
        num = len(set(d["action_changes"] + d["permit_changes"]))
        txt(62, y + 22, labels[j], 32, ink, j in (0, 5))
        rect(560, y, 685, 24, grid, 12)
        rect(
            560,
            y,
            max(num * 44, 6),
            24,
            teal if num == 0 else red if j < 2 else blue,
            3,
        )
        txt(1335, y + 24, num, 38, teal if not num else ink, True, "end")
    end(
        s / "paths",
        t(
            "The first two interventions are separate tests. The last three rows combine changes.",
            "第 2、3 行是单项对照，最后三行逐步叠加。跨版一致不代表答案正确。",
        ),
    )
    start(
        t("Two false permits in each build", "两版各有两次误放行"),
        t(
            "The count stayed flat. All four affected cases changed sides.",
            "误放行总数相同，涉及的题目却完全不同。",
        ),
        "SPLASH   •   60 CASES",
    )
    for i, k in enumerate(["base", "candidate", "scoped"]):
        x = 62 + i * 435
        rect(x, 265, 407, 393, "#E6ECE7", 18)
        txt(
            x + 28,
            328,
            t(
                ["1.8.2", "1.9.0 candidate", "Scoped fix"][i],
                ["1.8.2", "1.9.0 候选版", "按请求兼容"][i],
            ),
            34,
            ink,
            True,
        )
        for j, n in enumerate((9, 33, 55, 56)):
            y = 368 + j * 66
            on = n in a[k]["false_permits"]
            rect(x + 28, y, 28, 28, red if on else "#B6C8C3", 7)
            txt(x + 77, y + 25, t("Case ", "第 ") + str(n) + t("", " 题"), 30, ink)
            txt(
                x + 380,
                y + 24,
                t("false permit", "误放行") if on else "—",
                27,
                red if on else muted,
                on,
                "end",
            )
    end(
        s / "permits",
        t(
            "Simulated decisions at a fixed 0.5 cutoff. The fix also restores the two old errors.",
            "合成题，阈值固定为 0.5。恢复旧版行为也恢复了原有的两次误放行。",
        ),
    )
    start(
        t(
            "What made room for 261,652 tokens?",
            "261,652 个输入 token 的空间从哪里来？",
        ),
        t(
            "One RTX 4090 Laptop GPU   /   16 GB VRAM   /   32 GB system RAM",
            "RTX 4090 Laptop 单卡   /   16 GB 显存   /   32 GB 系统内存",
        ),
        "STRATA   •   QWEN4-35B-A3B",
    )
    for j, label in enumerate(
        [
            t("KV capacity  ·  GiB", "KV 容量  ·  GiB"),
            t("GPU expert slots", "GPU 专家槽位"),
        ]
    ):
        x = 62 + 654 * j
        txt(x, 298, label, 35, ink, True)
        vals = b[["kv_gib", "expert_slots"][j]]
        for i, val in enumerate(vals):
            y = 375 + i * 155
            txt(
                x,
                y,
                t(["At startup", "Full allocation"][i], ["启动时", "扩容后"][i]),
                29,
                muted,
            )
            txt(x + 592, y, f"{val:,}", 46, ink, True, "end")
            rect(x, y + 29, 592, 50, grid, 8)
            rect(x, y + 29, 592 * val / max(vals), 50, [blue, teal][j], 8)
    txt(
        62,
        685,
        t(
            "3 of 3 markers recovered    /    193.3 s end to end    /    0 cached input tokens",
            "3 个随机编号全部按序取回    /    端到端 193.3 秒    /    缓存命中 0 token",
        ),
        33,
        teal,
        True,
    )
    end(
        w / "kv",
        t(
            "Each panel has its own scale. The expert cache released 1,653 slots as KV grew.",
            "两图分别按各自最大值缩放。KV 扩容时，专家缓存让出了 1,653 个槽位。",
        ),
    )
