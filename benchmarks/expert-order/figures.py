"""Render standalone SVG diagrams and 1800px PNGs using librsvg."""

from audit import load, check, aggregate, paired, SHORT, LONG, ROOT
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
rows = load("holdout")
check("holdout", rows)
long = load("all-blocks")
check("all-blocks", long)
for zh in (False, True):
    start(tr("预读的专家，有多少用上了？", "How many prefetched experts were used?"))
    label(
        56,
        217,
        tr(
            "2 GiB 专家缓存   /   936 个槽位   /   24 道留出题",
            "2 GiB expert cache    /    936 slots    /    24 held-out prompts",
        ),
        32,
    )
    for j, (mode, name, color) in enumerate(
        [
            ("base", tr("按编号", "Expert ID"), grey),
            ("bands", tr("按热度分两组", "Two bands"), "#407a83"),
            ("rank", tr("按热度逐层排序", "Frequency rank"), teal),
        ]
    ):
        y = 308 + 113 * j
        val = aggregate([r for r in rows if r["policy"] == mode])["useful"]
        label(56, y, name, 36, ink, 600)
        box(373, y - 33, 596, 38, "#dceae6", 4)
        box(373, y - 33, 596 * val / 100, 38, color, 4)
        label(1144, y, f"{val:.2f}%", 39, color, 700, "end")
    box(56, 606, 1088, 2, "#c7d7d1")
    label(
        56,
        668,
        tr("驻留命中率几乎不变，约为 9.4%。", "Resident hit rate stayed near 9.4%."),
        36,
        teal,
        700,
    )
    label(
        56,
        719,
        tr(
            "各请求中完整预读后实际使用的比例，取中位数。",
            "Median share of completed prefetches used, per request.",
        ),
        30,
        grey,
    )
    save("useful")
    start(tr("读得更少，有时反而更慢", "Fewer bytes, sometimes a longer wait"))
    label(
        56,
        218,
        tr(
            "预计算排序，尚未限长   /   与按编号读取逐题配对",
            "Precomputed order before the cutoff   /   Paired with ID order",
        ),
        31,
    )
    label(450, 294, tr("减少量", "Reduction"), 30, grey, 600, "middle")
    label(794, 294, "0", 29, grey, 600, "middle")
    label(1026, 294, tr("增加量", "Increase"), 30, grey, 600, "middle")
    for row, ids in enumerate([SHORT, LONG]):
        a = paired([r for r in long if r["case"] in ids], "rank")
        y = 376 + 166 * row
        label(
            56,
            y,
            tr("短输入" if row == 0 else "长输入", "Short" if row == 0 else "Long"),
            36,
            ink,
            700,
        )
        label(56, y + 46, tr(f"{a['pairs']} 对", f"{a['pairs']} pairs"), 28, grey)
        for j, key in enumerate(["bytes_saved", "time_saved"]):
            v = -a[key]
            w = abs(v) * 21
            yy = y + j * 55
            label(
                218,
                yy,
                tr("读取量" if j == 0 else "耗时", "Bytes" if j == 0 else "Time"),
                32,
            )
            box(794 - w if v < 0 else 794, yy - 28, w, 32, teal if v < 0 else rust, 3)
            label(
                round(784 - w if v < 0 else 804 + w),
                yy,
                f"{v:+.2f}%",
                31,
                teal if v < 0 else rust,
                700,
                "end" if v < 0 else "start",
            )
    box(793, 312, 2, 312, grey)
    box(56, 658, 1088, 2, "#c7d7d1")
    label(
        56,
        714,
        tr(
            "逻辑读取量与端到端耗时相对变化的中位数。",
            "Median paired change in logical bytes and elapsed time.",
        ),
        31,
        grey,
    )
    save("tradeoff")
