"""Rebuild the two bilingual prefix-resume figures from the public CSV."""

from pathlib import Path
import csv
import subprocess
from html import escape

root = Path(__file__).resolve().parents[1] / "benchmarks/prefix-resume"
data = {
    (r["arm"], int(r["case"]), int(r["turn"])): r
    for r in csv.DictReader((root / "branches.csv").open())
}
ink = "#102d33"
teal = "#087669"
red = "#b74021"
pale = "#dceae6"
sand = "#fbf8ee"


def box(x, y, w, h, c, r=0):
    out.append(
        f'<rect x="{x}" y="{y}" width="{w:.2f}" height="{h}" rx="{r}" fill="{c}"/>'
    )


def label(x, y, s, size=34, c=ink, b=500, anchor="start"):
    out.append(
        f'<text x="{x}" y="{y}" font-size="{size}" fill="{c}" font-weight="{b}" text-anchor="{anchor}">{escape(s)}</text>'
    )


def start(t):
    out.clear()
    out.append(
        f'<svg xmlns="http://www.w3.org/2000/svg" width="1200" height="760" viewBox="0 0 1200 760" font-family="Helvetica Neue, PingFang SC, sans-serif"><title>{escape(t)}</title>'
    )
    box(0, 0, 1200, 760, sand)
    box(56, 52, 34, 10, teal)
    label(108, 66, "QWEN4   /   LOCAL INFERENCE LAB", 25, teal, 700)
    label(1144, 66, "SPLASH   ·   M3 MAX", 25, teal, 700, "end")
    label(56, 153, t, 55, ink, 700)


def save(stem):
    name = stem + ("-zh" if zh else "")
    src = root / (name + ".svg")
    src.write_text("\n".join(out + ["</svg>"]) + "\n")
    subprocess.run(
        ["rsvg-convert", "-w", "1800", "-o", str(src.with_suffix(".png")), str(src)],
        check=True,
    )


out = []
for zh in (False, True):

    def tr(cn, en):
        return cn if zh else en

    start(
        tr("匹配 9,248 个 token，能从哪里恢复？", "9,248 matched. Where can we resume?")
    )
    label(
        56,
        217,
        tr(
            "同一段前缀，首次修改末尾时比较两种策略",
            "Same prefix, same first edit, two checkpoint policies",
        ),
        33,
    )
    for y, arm, left in [
        (297, "base", tr("原版", "Original")),
        (489, "mix", tr("增加状态点", "Extra checkpoint")),
    ]:
        r = data[arm, 5, 1]
        kv, n = int(r["kv_match"]), int(r["resumed"])
        width = 1088 * n / kv
        label(56, y, left, 37, ink, 700)
        label(1144, y, tr(f"从 {n:,} 恢复", f"Resume at {n:,}"), 37, teal, 700, "end")
        box(56, y + 24, 1088, 52, red)
        box(56, y + 24, width, 52, teal)
        label(56, y + 125, tr("重复计算", "Recompute"), 31, red, 600)
        label(1144, y + 125, f"{kv-n:,} tokens", 37, red, 700, "end")
    box(56, 655, 1088, 2, "#c7d7d1")
    label(
        56,
        708,
        tr(
            "仅画出匹配的前缀。两组还需处理末尾 52 个 token。",
            "Matched prefix only. Both runs also process the final 52 tokens.",
        ),
        32,
    )
    save("resume")
    start(tr("为什么第二次编辑快得多？", "Why was the second edit faster?"))
    label(
        56,
        218,
        tr(
            "原版 · 同一段 9,300 token 输入，只改任务编号",
            "Original build   /   9,300 tokens   /   Only the task ID changes",
        ),
        32,
    )
    for j, name in enumerate(
        [
            tr("首次输入", "Cold prompt"),
            tr("第一次编辑", "First edit"),
            tr("第二次编辑", "Second edit"),
        ]
    ):
        y = 306 + 130 * j
        row = data["base", 5, j]
        ms = float(row["first_text_ms"])
        label(56, y, name, 37, ink, 700)
        label(1144, y, f"{ms/1000:.3f} s", 40, teal, 700, "end")
        box(56, y + 24, 1088, 35, pale)
        box(
            56, y + 24, 1088 * ms / float(data["base", 5, 0]["first_text_ms"]), 35, teal
        )
    box(56, 655, 1088, 2, "#c7d7d1")
    label(
        56,
        708,
        tr(
            "从发出请求到首段可见文本。每次编辑各测一次。",
            "Time to first visible text. One observation per edit.",
        ),
        32,
    )
    save("edits")
