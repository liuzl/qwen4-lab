"""Render standalone SVG diagrams and 1800px PNGs using librsvg."""

from audit import read, groups, ROOT
from statistics import median
from html import escape
import subprocess


def box(x, y, w, h, c, r=0):
    parts.append(
        f'<rect x="{x:.2f}" y="{y}" width="{w:.2f}" height="{h}" rx="{r}" fill="{c}"/>'
    )


def label(x, y, s, size=34, c="#112f35", b=500, anchor="start"):
    parts.append(
        f'<text x="{x}" y="{y}" font-size="{size}" fill="{c}" font-weight="{b}" text-anchor="{anchor}">{escape(s)}</text>'
    )


def start(title):
    parts.clear()
    parts.append(
        f'<svg xmlns="http://www.w3.org/2000/svg" width="1200" height="760" viewBox="0 0 1200 760" font-family="Helvetica Neue, PingFang SC, sans-serif"><title>{escape(title)}</title>'
    )
    box(0, 0, 1200, 760, "#fbf8ee")
    box(56, 52, 34, 10, teal)
    label(108, 66, "QWEN4   /   LOCAL INFERENCE LAB", 25, teal, 700)
    label(1144, 66, "CLEF-2   ·   M3 MAX", 25, teal, 700, "end")
    label(56, 152, title, 52, ink, 700)


def save(stem):
    src = ROOT / (stem + ("-zh" if zh else "") + ".svg")
    src.write_text("\n".join(parts + ["</svg>"]) + "\n")
    subprocess.run(
        ["rsvg-convert", "-w", "1800", "-o", str(src.with_suffix(".png")), str(src)],
        check=True,
    )


def tr(c, e):
    return c if zh else e


ink = "#112f35"
teal = "#087669"
grey = "#536772"
rust = "#b74021"
parts = []
samples = groups(read("requests"))
small = samples[2, "short"]


def med(key):
    return median(r[key] for r in small)


def dot(x, y, r, c):
    parts.append(f'<circle cx="{x:.2f}" cy="{y}" r="{r}" fill="{c}"/>')


for zh in (False, True):
    start(tr("我差点重写的 7 毫秒", "The 7 ms I nearly rewrote"))
    label(
        56,
        212,
        tr(
            "64 个短请求   /   301–336 token   /   2 GiB 专家缓存",
            "64 short requests    /    301–336 tokens    /    2 GiB expert cache",
        ),
        32,
        grey,
    )
    box(56, 264, 1088, 52, "#d6e3e0")
    share = med("pct")
    box(56, 264, 1088 * share / 100, 52, rust)
    box(61, 317, 3, 38, rust)
    label(57, 407, f"{share:.2f}%", 68, rust, 700)
    label(
        304,
        387,
        tr("文件交接和联合头合计占比", "File handoff and decision head combined"),
        36,
        ink,
        600,
    )
    for j, (name, key) in enumerate(
        [
            (tr("文件交接", "File handoff"), "file"),
            (tr("MLX 联合头", "MLX head"), "head"),
            (tr("端到端", "End to end"), "total"),
        ]
    ):
        x = 56 + j * 370
        box(x, 472, 342, 133, "#e6eeea", 12)
        label(x + 22, 518, name, 32, grey)
        label(x + 22, 579, f"{med(key):.2f} ms", 44, teal if j != 2 else ink, 700)
    label(
        56,
        686,
        tr(
            "各项分别取中位数。占比先逐条计算，再取中位数。",
            "Each time is a median. The share is calculated per request",
        ),
        32,
        grey,
    )
    label(
        56,
        726,
        tr(
            "灰色部分为其余请求时间。",
            "before taking the median. Grey shows the remaining time.",
        ),
        30,
        grey,
    )
    save("budget")
    start(tr("大多数请求落在 1% 附近", "How much time could a rewrite save?"))
    label(
        56,
        212,
        tr(
            "文件交接与联合头占端到端时间的比例",
            "File handoff and decision head as a share of total time",
        ),
        34,
        grey,
    )
    for tick in range(5):
        x = 363 + tick * 151
        box(x, 288, 2, 329, "#cfddd8")
        label(x, 270, f"{tick}%", 27, grey, 500, "middle")
    label(1142, 270, tr("中位数", "Median"), 27, rust, 600, "end")
    for j, (cap, kind) in enumerate(
        [(2, "short"), (4, "short"), (2, "long"), (4, "long")]
    ):
        y = 330 + 81 * j
        name = tr("短" if kind == "short" else "长", kind)
        rows = samples[cap, kind]
        label(56, y + 11, f"{cap} GiB · {name} ({len(rows)})", 31, ink, 600)
        for i, r in enumerate(rows):
            dot(363 + 151 * r["pct"], y + ((i * 5) % 11 - 5) * 4, 5.3, teal)
        v = median(r["pct"] for r in rows)
        box(360 + 151 * v, y - 28, 6, 56, rust)
        label(1142, y + 12, f"{v:.2f}%", 36, rust, 700, "end")
    dot(64, 670, 7, teal)
    label(
        86,
        680,
        tr(
            "一个点代表一个请求，纵向错开便于阅读。",
            "One dot per request. Vertical offsets separate nearby points.",
        ),
        31,
        grey,
    )
    label(
        56,
        728,
        tr(
            "短输入 301–336 token，长输入 902–912 token。",
            "Short inputs span 301–336 tokens. Long inputs span 902–912.",
        ),
        30,
        grey,
    )
    save("share")
