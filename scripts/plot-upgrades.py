"""Generate editable SVGs and 2x PNGs from the public upgrade records."""

import csv
import json
import subprocess
from html import escape
from pathlib import Path
from statistics import median

ROOT = Path(__file__).resolve().parents[1] / "benchmarks"
OUT = ROOT / "upgrade-figures"
INK, PAPER, MUTED, GRID = "#0C3039", "#FAF8F1", "#486269", "#CEDAD7"
TEAL, BLUE, RED, GOLD = "#007668", "#3455A2", "#B83425", "#C86706"
MINT, ICE, PEACH, WHITE = "#D4F1E6", "#DFE8FA", "#FBE7CE", "#FFFFFF"
V = []


def check(ok, msg):
    if not ok:
        raise ValueError(msg)


def T(en, cn):
    return cn if zh else en


def box(x, y, w, h, fill, r=0):
    V.append(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{r}" fill="{fill}"/>')


def line(x, y, x2, y2, c=GRID, w=2, dash="none"):
    V.append(
        f'<path d="M{x} {y} L{x2} {y2}" stroke="{c}" stroke-width="{w}" stroke-dasharray="{dash}" fill="none"/>'
    )


def dot(x, y, r, c):
    V.append(f'<circle cx="{x}" cy="{y}" r="{r}" fill="{c}"/>')


def text(x, y, label, size=30, c=INK, bold=False, anchor="start"):
    V.append(
        f'<text x="{x}" y="{y}" font-size="{size}" font-weight="{700 if bold else 400}" fill="{c}" text-anchor="{anchor}">{escape(str(label))}</text>'
    )


def mid(x, y, label, size=30, c=INK, bold=True):
    text(x, y, label, size, c, bold, "middle")


def arrow(x, y, x2, y2, c=TEAL):
    line(x, y, x2, y2, c, 4)
    dx, dy = (x2 - x), (y2 - y)
    length = (dx**2 + dy**2) ** 0.5
    dx, dy = dx / length, dy / length
    for sign in [-1, 1]:
        line(x2, y2, x2 - 12 * dx + sign * 9 * dy, y2 - 12 * dy - sign * 9 * dx, c, 4)


def begin(height, index, tag, title, desc):
    V.clear()
    V.append(
        f'<svg xmlns="http://www.w3.org/2000/svg" width="1200" height="{height}" viewBox="0 0 1200 {height}" font-family="Helvetica Neue,Hiragino Sans GB,Noto Sans CJK SC,DejaVu Sans,sans-serif" role="img" aria-labelledby="title desc">\n<title id="title">{escape(title)}</title><desc id="desc">{escape(desc)}</desc>'
    )
    box(0, 0, 1200, height, PAPER)
    box(0, 0, 1200, 10, TEAL)
    for j, l in enumerate([32, 21, 12]):
        box(48, 35 + 10 * j, l, 6, TEAL, 3)
    text(94, 58, "QWEN4 LAB    /    " + tag, 24, TEAL, True)
    text(1152, 58, f"0{index}   /   05", 24, MUTED, True, "end")
    text(45, 130, title, 49, INK, True)
    text(48, 180, desc, 27, MUTED)
    return height


def finish(name, h, foot):
    box(0, h - 78, 1200, 78, INK)
    mid(600, h - 29, foot, 25, WHITE, False)
    path = OUT / (name + ("-zh" if zh else ""))
    path.with_suffix(".svg").write_text("\n".join(V + ["</svg>", ""]), encoding="utf-8")
    subprocess.run(
        [
            "rsvg-convert",
            "-z",
            "2",
            "-o",
            str(path.with_suffix(".png")),
            str(path.with_suffix(".svg")),
        ],
        check=True,
    )


def projection():
    h = begin(
        890,
        1,
        "SPLASH   •   APPLE9",
        T("One booking, two kernel paths", "同一笔订单，两条计算路径"),
        T(
            "Layer 0  /  Hyper-connection down projection  /  Prompt rows 96–224",
            "第 0 层超连接下投影    /    局部放大 96–224 行",
        ),
    )

    def X(n):
        return 220 + 7 * (n - 96)

    box(X(128), 236, X(192) - X(128), 356, PEACH, 12)
    mid(
        X(160),
        272,
        T("129–192 rows change paths", "输入为 129–192 行时选路改变"),
        25,
        "#904405",
    )
    for y, n, label in [(322, 128, "1.8.2"), (470, 192, "1.9.0")]:
        text(52, y + 52, label, 35, INK, True)
        box(X(96), y, X(n) - X(96), 82, BLUE, 9)
        box(X(n), y, X(224) - X(n), 82, TEAL, 9)
        mid((X(96) + X(n)) / 2, y + 52, "Staged", 31, WHITE)
        mid((X(n) + X(224)) / 2, y + 52, "Prefill", 31, WHITE)
        mid(X(n), y - 10, n, 28, INK)
    for n, c in [(166, RED), (203, INK)]:
        x = X(n)
        for lo, hi in [(298, 322), (404, 470), (552, 598)]:
            line(x, lo, x, hi, c, 3, "7 6")
        for y in (322, 470):
            dot(x, y, 11, WHITE)
            dot(x, y, 7, c)
        box(x - 58, 580, 116, 56, c, 16)
        mid(x, 619, n, 34, WHITE)
    for x, n, kind, result, c, bg in [
        (48, 166, T("Permission", "许可问题"), "Prefill → Staged", RED, PEACH),
        (612, 203, T("Action", "动作问题"), "Prefill → Prefill", TEAL, MINT),
    ]:
        box(x, 662, 540, 125, bg, 15)
        text(x + 26, 706, f"{kind}   /   {n}", 29, c, True)
        text(x + 26, 761, result, 38, INK, True)
    finish(
        "projection",
        h,
        T(
            "The 203-row prompt first diverged at the GDN output, after this projection.",
            "203 行的动作问题直到后面的 GDN 分支输出才首次观测到差异。",
        ),
    )


def matrix():
    with (ROOT / "splash-numerical-drift/cases.csv").open(encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    arms = [
        "base",
        "candidate",
        "rope",
        "scan",
        "both",
        "projection",
        "step16",
        "scoped",
    ]
    data = {(r["arm"], int(r["id"])): r for r in rows}
    check(len(rows) == len(data) == 512, "matrix coverage")
    check(
        data["rope", 63]["action"] != data["base", 63]["action"]
        and data["rope", 63]["permit"] != data["base", 63]["permit"],
        "case 63 annotation",
    )
    labels = T(
        [
            "Reference",
            "Candidate",
            "Old RoPE",
            "GDN scan",
            "Both",
            "+ Cutoff",
            "+ Step 16",
            "Scoped",
        ],
        [
            "基线",
            "候选版",
            "仅旧 RoPE",
            "仅逐行 GDN",
            "两项合用",
            "加投影边界",
            "步长改为 16",
            "请求级兼容",
        ],
    )
    h = begin(
        1270,
        2,
        "SPLASH   •   64 CASES",
        T("Which decisions changed?", "哪些题的决策变了？"),
        T(
            "Eight configurations compared with 1.8.2. Each column is one case ID.",
            "8 组配置分别与 1.8.2 比较。每列代表一道题，编号从 0 开始。",
        ),
    )

    # Hundreds of unchanged cells share one local shape.
    V.append('<defs><rect id="match" width="26" height="32" rx="4" fill="#DBE3DF"/></defs>')

    def cell(x, y, k):
        if k == "same":
            V.append(f'<use href="#match" x="{x}" y="{y}"/>')
            return
        box(
            x,
            y,
            26,
            32,
            {
                "action": BLUE,
                "permit": GOLD,
                "new": RED,
                "both": BLUE,
            }[k],
            4,
        )
        if k == "both":
            V.append(f'<path d="M{x} {y+32}l26 -32v32Z" fill="{GOLD}"/>')
        if k == "new":
            mid(x + 13, y + 25, "!", 25, WHITE)

    for x, k, label in zip(
        [48, 202, 374, 570, 736],
        ["same", "action", "permit", "both", "new"],
        T(
            ["Same", "Action", "Permit", "Both", "New false permit"],
            ["一致", "动作变", "许可变", "两者变", "新增误放行"],
        ),
        strict=True,
    ):
        cell(x, 218, k)
        text(x + 38, 244, label, 25, INK, True)
    for band in range(2):
        top = 326 + band * 435
        text(48, top - 10, T("Case ID", "题号"), 24, MUTED, True)
        for j in range(32):
            i = j + 32 * band
            x = 218 + j * 29 + 6 * (j // 8)
            if i == 60:
                box(x - 2, top - 39, 119, 384, "#F2E3C8", 6)
            mid(x + 13, top - 10, i, 21, MUTED)
        for row, (arm, label) in enumerate(zip(arms, labels, strict=True)):
            y = top + row * 42
            text(48, y + 25, label, 25, TEAL if row == 7 else INK, row in (1, 7))
            for j in range(32):
                i = j + band * 32
                v = data[arm, i]
                ref = data["base", i]
                act = v["action"] != ref["action"]
                permit = v["permit"] != ref["permit"]
                k = (
                    "both"
                    if act and permit
                    else "action"
                    if act
                    else "permit"
                    if permit
                    else "same"
                )
                if permit and v["expected_permit"] == "0" and v["permit"] == "1":
                    check(not act, "new false permit also changed action")
                    k = "new"
                cell(218 + j * 29 + 6 * (j // 8), y, k)
    text(
        48,
        1151,
        T(
            "IDs 60–63 are ungraded follow-ups. Gray cells include baseline errors.",
            "浅黄底的 60–63 题只比较变化。灰色表示与基线一致，也可能是同样的错误。",
        ),
        27,
        MUTED,
    )
    finish(
        "matrix",
        h,
        T(
            "Old RoPE alone changed both outputs for case 63. Count that case once.",
            "仅恢复旧 RoPE 时，第 63 题的动作和许可同时变化，按一道题计。",
        ),
    )


def memory(d):
    check(
        d["near"]["tokens"] == 261652
        and d["expert_slots"][0] - d["expert_slots"][1] == 1653,
        "memory annotations",
    )
    h = begin(
        1100,
        3,
        "STRATA   •   RTX 4090 LAPTOP",
        T("Where the long context fits", "长上下文的空间从哪里来？"),
        T(
            "One request   /   261,652 input tokens   /   Schematic, sizes not to scale",
            "单路请求    /    261,652 个输入 token    /    示意图，面积不代表容量",
        ),
    )
    box(48, 220, 1104, 399, INK, 22)
    text(82, 278, T("GPU   /   16 GB VRAM", "GPU   /   16 GB 显存"), 30, WHITE, True)
    box(80, 308, 1040, 62, "#24505B", 10)
    mid(
        600,
        350,
        T("Resident model weights and working buffers", "常驻模型权重与工作缓冲区"),
        29,
        WHITE,
    )
    for j, x in enumerate([80, 647]):
        mid(
            x + 236,
            421,
            T(["At startup", "After KV growth"][j], ["启动时", "KV 扩容后"][j]),
            29,
            WHITE,
        )
        for k, (label, val, c) in enumerate(
            [
                ("KV", f"{d['kv_gib'][j]:.2f} GiB", MINT),
                (T("Expert slots", "专家槽位"), f"{d['expert_slots'][j]:,}", ICE),
            ]
        ):
            y = 445 + 75 * k
            box(x, y, 473, 65, c, 9)
            text(x + 20, y + 43, label, 28, INK, True)
            text(x + 450, y + 45, val, 34, INK, True, "end")
    arrow(569, 478, 628, 478, "#7CF5CF")
    arrow(569, 552, 628, 552, "#7CF5CF")
    arrow(254, 705, 254, 625)
    text(280, 674, T("Expert transfers", "专家权重传输"), 26, TEAL, True)
    arrow(918, 705, 918, 625, BLUE)
    text(887, 674, T("PLE rows", "PLE 查表"), 26, BLUE, True, "end")
    box(48, 714, 1104, 108, "#E1EBE7", 15)
    text(80, 756, T("Host RAM   /   32 GB", "系统内存   /   32 GB"), 29, INK, True)
    text(80, 796, T("Resident experts", "驻留专家"), 27, MUTED)
    text(655, 778, T("Memory-mapped PLE", "内存映射的 PLE 表"), 29, BLUE, True)
    line(600, 730, 600, 806, "#ADBFBA")
    arrow(254, 897, 254, 829)
    arrow(918, 897, 918, 829, BLUE)
    box(48, 904, 1104, 90, "#E7E3D8", 15)
    text(80, 961, T("SSD   /   Expert files", "SSD   /   专家权重文件"), 29, INK, True)
    text(
        655, 961, T("GGUF shard 2   /   PLE", "GGUF 第二分片   /   PLE"), 29, INK, True
    )
    finish(
        "memory",
        h,
        T(
            "Growing KV displaced 1,653 GPU expert slots. The model still used RAM and SSD.",
            "KV 扩容让 GPU 腾出 1,653 个专家槽位。推理仍需系统内存和 SSD。",
        ),
    )


def curve():
    runs = json.loads((ROOT / "strata-laptop-256k/runs.json").read_text())
    h = begin(
        984,
        4,
        "STRATA   •   96 OUTPUT TOKENS",
        T("The fourth request was faster", "第四次请求的解码更快"),
        T(
            "Median decode speed   /   2 fresh processes per version   /   Zero prefix reuse",
            "解码速度中位数    /    每版启动两个新进程    /    前缀复用均为零",
        ),
    )

    def X(i):
        return 151 + 291 * i

    def Y(v):
        return 695 - v * 4.1

    for val in range(0, 101, 20):
        y = Y(val)
        line(112, y, 1120, y)
        text(94, y + 9, val, 25, MUTED, False, "end")
    text(50, 247, "token/s", 26, MUTED, True)
    for i in range(4):
        mid(X(i), 742, T("Request " + str(i + 1), f"第 {i+1} 次"), 27)
    series = []
    for side in ("old", "new"):
        group = [runs[side + x] for x in "CD"]
        values = []
        for pair in zip(*(r["requests"] for r in group), strict=True):
            check(
                all(
                    r["generated"] == 96 and r["reused"] == 0 and r["prompt"] == 29
                    for r in pair
                ),
                "timing protocol",
            )
            values.append(median(1000 * v["generated"] / v["decode_ms"] for v in pair))

        series.append((group[0]["version"], values))
    for j, (version, values) in enumerate(series):
        color = TEAL if j else BLUE

        def marker(x, y):
            if j:
                dot(x, y, 10, color)
                dot(x, y, 4, WHITE)
            else:
                box(x - 13, y - 13, 26, 26, color, 3)

        marker(664 + 246 * j, 224)
        text(690 + 246 * j, 234, version, 29, color, True)
        for i in range(3):
            line(
                X(i),
                Y(values[i]),
                X(i + 1),
                Y(values[i + 1]),
                color,
                5,
                "12 9" if j else "none",
            )
        for i, val in enumerate(values):
            x = X(i)
            y = Y(val)
            marker(x, y)
            above = val > series[1 - j][1][i] or (val == series[1 - j][1][i] and j == 0)
            baseline = y + (-32 if above else 54)
            box(x - 49, baseline - 28, 98, 35, PAPER, 6)
            mid(
                x,
                baseline,
                f"{val:.2f}",
                32,
                color,
            )
        ratio = values[-1] / values[0]
        box(48 + 558 * j, 777, 544, 93, ICE if not j else MINT, 12)
        text(76 + 558 * j, 834, T("Fourth / first", "第四次 / 第一次"), 27, color, True)
        text(561 + 558 * j, 839, f"{ratio:.2f}×", 41, color, True, "end")
    finish(
        "decode",
        h,
        T(
            "Expert caching may contribute. This test did not isolate its effect.",
            "专家缓存可能有贡献。这组对照没有单独测量它的作用。",
        ),
    )


def workflow():
    h = begin(
        1520,
        5,
        "INFERENCE   •   RELEASE CHECKS",
        T("When is an upgrade ready?", "什么时候可以升级？"),
        T(
            "A release decision for one workload, with a tested way back",
            "先为实际负载约定验收条件，再验证新旧路径和回退能力",
        ),
    )
    rows = [
        (
            "Freeze the inputs",
            "固定输入",
            "Weights, token IDs, option order, flags",
            "权重、token ID、选项顺序和参数",
        ),
        (
            "Measure the baseline",
            "测量基线",
            "Replay each case on each build",
            "每个版本对每道题各运行两次",
        ),
        (
            "Check each decision",
            "逐题比较",
            "New errors, resolved errors, score drift",
            "新增错误、已解决的错误、分数漂移",
        ),
        (
            "Verify cache and overlap",
            "核对缓存与并发",
            "Actual hit counts and server intervals",
            "实际命中数和服务端请求重叠区间",
        ),
        (
            "Test resource limits",
            "测试资源边界",
            "Long input, memory, cold start, wake",
            "长文、内存、冷启动和唤醒",
        ),
        (
            "Compare performance",
            "对照性能",
            "Fixed output length and end-to-end time",
            "固定输出长度，比较端到端耗时",
        ),
        (
            "Rehearse rollback",
            "演练回退",
            "Reject a startup and test the old build",
            "模拟启动失败，再验证旧版推理",
        ),
        (
            "Release and observe",
            "受控上线与观察",
            "Check live requests and error rates",
            "验证真实请求，跟踪错误率",
        ),
    ]
    for i, (en, cn, sub, subcn) in enumerate(rows):
        y = 224 + i * 140
        if i < 7:
            arrow(395, y + 111, 395, y + 137)
        box(48, y, 694, 110, INK if i == 7 else "#E4EDE8", 14)
        dot(103, y + 55, 32, TEAL if i != 7 else "#275563")
        mid(103, y + 65, "%02d" % (i + 1), 26, WHITE)
        text(159, y + 46, T(en, cn), 32, WHITE if i == 7 else INK, True)
        text(159, y + 85, T(sub, subcn), 25, WHITE if i == 7 else MUTED)
    for y, title, lines in [
        (
            504,
            T("Hold", "暂停上线"),
            T(
                [
                    "Locate the first",
                    "difference. Isolate",
                    "one change. Rerun",
                    "the full suite.",
                ],
                ["定位首个差异，", "单独验证一项改动，", "再跑完整题集。"],
            ),
        ),
        (
            1204,
            T("Roll back", "回退"),
            T(
                ["Verify the previous", "build with a request."],
                ["切回旧版，", "用实际请求复核。"],
            ),
        ),
    ]:
        arrow(748, y + 55, 806, y + 55, RED)
        box(814, y, 338, 124 + 36 * len(lines), PEACH, 16)
        text(
            837,
            y + 42,
            T("IF CHECKS FAIL", "验收未通过")
            if y == 504
            else T("IF LIVE CHECKS FAIL", "线上检查失败"),
            22,
            RED,
            True,
        )
        text(837, y + 89, title, 34, RED, True)
        for j, label in enumerate(lines):
            text(837, y + 132 + j * 36, label, 26, INK)
    line(985, 504, 985, 418, RED, 4, "8 6")
    arrow(985, 418, 750, 418, RED)
    finish(
        "workflow",
        h,
        T(
            "Advance only when the agreed checks pass. Record unresolved risks at each step.",
            "每一步都应满足事先约定的条件再继续，并记录尚未解决的风险。",
        ),
    )


if __name__ == "__main__":
    OUT.mkdir(exist_ok=True)
    for zh in (False, True):
        projection()
        matrix()
        memory(json.loads((ROOT / "strata-laptop-256k/retrieval.json").read_text()))
        curve()
        workflow()
