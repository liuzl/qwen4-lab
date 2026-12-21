"""Draw the GB10 figures from the published data. Requires rsvg-convert."""

import json
import subprocess
from html import escape
from pathlib import Path

DATA = Path(__file__).resolve().parents[1] / "benchmarks/sparkles-gb10"
OUT = DATA / "figures"
OUT.mkdir(exist_ok=True)
obs = json.loads((DATA / "observations.json").read_text())
runs = json.loads((DATA / "runs.json").read_text())
ink = "#102C38"
muted = "#496471"
paper = "#FAF8F2"
green = "#007662"
red = "#C54128"
blue = "#3658AA"
grid = "#CCD7D6"
mint = "#50EDBF"
amber = "#FFBB6A"
white = "#F4FAF9"
navy = "#092933"
slate = "#ACCAD0"
elements = []


def line(x, y, u, v, c=grid, w=2, dash=""):
    extra = f' stroke-dasharray="{dash}"' if dash else ""
    elements.append(
        f'<path d="M{x},{y} L{u},{v}" stroke="{c}" stroke-width="{w}"{extra}/>'
    )


def rect(x, y, w, h, c, r=0):
    elements.append(
        f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{r}" fill="{c}"/>'
    )


def dot(x, y, r, c):
    elements.append(f'<circle cx="{x}" cy="{y}" r="{r}" fill="{c}"/>')


def text(x, y, value, size, c=ink, bold=False, anchor="start", mono=False):
    font = (
        "Menlo,DejaVu Sans Mono,monospace"
        if mono
        else "Helvetica Neue,Hiragino Sans GB,Noto Sans CJK SC,DejaVu Sans,sans-serif"
    )
    elements.append(
        f'<text x="{x}" y="{y}" font-size="{size}" font-weight="{700 if bold else 400}" font-family="{font}" text-anchor="{anchor}" fill="{c}">{escape(str(value))}</text>'
    )


def frame(section, title, subtitle, footer, dark=False):
    elements.clear()
    fg, sub, accent, bg, rule = (
        (white, slate, mint, navy, "#30505A")
        if dark
        else (ink, muted, green, paper, grid)
    )
    rect(0, 0, 1600, 900, bg)
    for i, h in enumerate([16, 32, 23, 40, 28]):
        rect(72 + i * 13, 63 - h / 2, 8, h, accent, 3)
    text(155, 74, "QWEN4 LAB", 32, fg, True, mono=True)
    text(1528, 74, section, 30, sub, anchor="end", mono=True)
    line(72, 108, 1528, 108, rule)
    text(70, 205, title, 78, fg, True)
    text(73, 266, subtitle, 38, sub)
    line(72, 802, 1528, 802, rule)
    text(72, 860, footer, 31, sub)


def save(name, w=1600, h=900):
    svg = (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}">'
        + "".join(elements)
        + "</svg>"
    )
    (OUT / (name + ".svg")).write_text(svg + "\n", encoding="utf-8")
    subprocess.run(
        ["rsvg-convert", "-o", str(OUT / (name + ".png"))],
        input=svg.encode(),
        check=True,
    )


def divergence(zh=False):
    order = obs["order"]
    route, step, token = [order[0][k] for k in ("route", "emission", "token")]
    if not all(
        [r[k] for k in ("route", "emission", "token")] == [route, step, token]
        for r in order
    ):
        raise ValueError("order comparisons differ")
    frame(
        "01   /   GREEDY DECODE",
        f"第 {token} 个 token 才出现分歧"
        if zh
        else f"The first mismatch came at token {token}",
        "温度为 0，种子为 42。只交换两条请求的提交顺序，间隔 5 毫秒。"
        if zh
        else "Temperature 0, seed 42. Two requests, 5 ms apart, in opposite orders.",
        "DGX Spark   /   Qwen4-35B-A3B     ·     四组对照结果一致，图示第 200–300 位。"
        if zh
        else "DGX Spark   /   Qwen4-35B-A3B     ·     Same positions in all four comparisons. Detail of tokens 200–300.",
        True,
    )

    def scale(n):
        return 598 + 9 * (n - 200)

    for i in range(200, 301, 10):
        x = scale(i)
        line(x, 345, x, 706, "#30505A", 2)
        if i % 20 == 0:
            text(x, 756, i, 34, slate, anchor="middle", mono=True)
    for i, (n, label, c) in enumerate(
        zip(
            (route, step, token),
            ("验证路径不同", "每步输出数量不同", "输出 token 不同")
            if zh
            else ("Verifier path differs", "Step size differs", "Output token differs"),
            ("#88BBFF", amber, mint),
        )
    ):
        y = 385 + i * 139
        text(72, y + 23, n, 65, c, True)
        text(217, y + 12, label, 34, white, True)
        for j in range(200, 301):
            dot(scale(j), y, 3.1, "#68858C")
        x = scale(n)
        line(598, y, x, y, c, 6)
        dot(x, y, 25, navy)
        dot(x, y, 17, c)
        dot(x, y, 6, navy)
    a, b = scale(route), scale(token)
    for x in (a, b):
        line(x, 338, x, 369 if x == a else 640, slate, 2, "6 7")
    line(a, 338, b, 338, slate)
    rect((a + b) / 2 - 148, 309, 296, 54, navy)
    text(
        (a + b) / 2,
        351,
        f"相隔 {token-route} 位" if zh else f"{token-route} positions",
        36,
        white,
        True,
        "middle",
    )
    text(73, 756, "输出位置" if zh else "Output position", 34, slate)
    save("token-283" + ("-zh" if zh else ""))


def memory():
    m = obs["memory"]
    old, warm, idle = [
        m[k] / 1024 for k in ("previous_idle_mib", "live_warm_mib", "live_idle_mib")
    ]
    frame(
        "02   /   GPU MEMORY",
        f"{old-idle:.2f} GiB less at idle",
        "Qwen4-35B-A3B + Clef-2   /   One DGX Spark, two generation workers",
        f"Process memory   ·   Clef releases after 60 s idle. One measured wake took {m['live_wake_ms']/1000:.2f} s.",
        True,
    )
    for y, label, v, c in [
        (370, "Original idle", old, "#98B6CC"),
        (522, "After wake", warm, amber),
        (674, "New idle", idle, mint),
    ]:
        text(74, y + 15, label, 43, white, True)
        end = 398 + v * 10.7
        rect(398, y - 35, v * 10.7, 70, c, 6)
        for i in range(10, 81, 10):
            if 398 + i * 10.7 < end:
                line(398 + i * 10.7, y - 35, 398 + i * 10.7, y + 35, navy, 3)
        text(1525, y + 21, f"{v:.2f}", 64, c, True, "end")
    for v in range(0, 81, 20):
        text(398 + 10.7 * v, 765, v, 31, slate, anchor="middle", mono=True)
    text(1525, 765, "GiB", 32, slate, anchor="end", mono=True)
    save("memory")


def workers():
    d = obs["instrumented"]
    frame(
        "03   /   CONCURRENCY",
        "Earlier starts, longer pauses",
        "From scheduler enqueue to first token and the longest gap during generation",
        "DGX Spark   /   Instrumented Qwen4 run   ·   28 mixed requests per mode. Network time excluded.",
    )
    for start, key, label in [
        (72, "first_ms", "Median time to first token"),
        (850, "gap_max_ms", "Largest token gap"),
    ]:
        text(start, 368, label, 44, ink, True)
        values = [d[k][key] for k in ("base", "peer")]
        for y, v, worker, c in zip(
            [488, 650], values, ["Serial", "Dual"], [blue, green]
        ):
            text(start, y, worker, 40, c, True)
            text(start + 650, y, f"{v:,.0f} ms", 50, ink, True, "end")
            rect(start, y + 26, 650, 42, "#E3E7E5", 6)
            rect(start, y + 26, 650 * v / max(values), 42, c, 6)
    line(799, 331, 799, 740, grid)
    text(72, 767, "Each panel uses its own scale, starting at zero.", 32, muted)
    save("workers")


def deadline(mobile=False):
    frame(
        "04   /   MIXED LOAD",
        "Six timeouts hidden by a faster run",
        "Decision latency in seconds   /   Two windows of 12 requests per configuration",
        "DGX Spark   /   Qwen4 + Clef-2     ·     Requests arrived 750 ms apart. Crosses mark HTTP 504 timeouts.",
    )
    if mobile:
        elements.clear()
        rect(0, 0, 800, 1320, paper)
        text(48, 72, "QWEN4 LAB   /   MIXED LOAD", 30, green, True, mono=True)
        text(46, 150, "Six missed deadlines", 58, ink, True)
        text(48, 206, "Decision time (s) by request number", 35, muted)
    for left, mode, name, c in [
        (72, "no_yield", "No yield", red),
        (836, "elastic", "75 ms yield", green),
    ]:
        if mobile:
            elements.append(
                f'<g transform="translate({48-left} {-42 if left==72 else 442})">'
            )
        rr = [r for r in runs if r["mode"] == mode]
        total = sum(d["exact"] for r in rr for d in r["decisions"])
        text(left, 352, name, 44, c, True)
        text(left + 673, 352, f"{total}/24 on time", 39, ink, True, "end")

        def X(i):
            return left + 74 + i * 52

        def Y(ms):
            return 695 - min(ms, 5000) * 0.053

        for t in (0, 2000, 5000):
            y = Y(t)
            line(
                left + 55,
                y,
                left + 670,
                y,
                red if t == 5000 else grid,
                2,
                "9 7" if t == 5000 else "",
            )
            text(left + 36, y + 11, t // 1000, 31, muted, anchor="end", mono=True)
        for j, r in enumerate(rr):
            for item in r["decisions"]:
                x = X(item["i"]) + j * 19
                y = Y(item["ms"])
                if item["code"] == 504:
                    for sign in (1, -1):
                        line(x - 7, y + sign * 8, x + 7, y - sign * 8, red, 5)
                else:
                    rect(x - 7, y, 14, 695 - y, c if j == 0 else "#7F909A", 2)
        for i in (0, 2, 5, 8, 11):
            text(X(i) + 9, 740, i + 1, 31, muted, anchor="middle", mono=True)
        text(left + 660, 409, "5 s deadline", 30, red, True, "end")
        if mobile:
            elements.append("</g>")
    if mobile:
        line(48, 1220, 752, 1220)
        text(48, 1282, "Color = run 1, gray = run 2, × = timeout.", 32, muted)
        save("deadlines-mobile", 800, 1320)
        return
    text(72, 783, "Request number", 30, muted)
    text(1525, 783, "Window 1 in color   /   Window 2 in gray", 30, muted, anchor="end")

    save("deadlines")


def mobile_trace(zh):
    elements.clear()
    rect(0, 0, 800, 960, navy)
    text(48, 70, "QWEN4 LAB   /   GREEDY DECODE", 30, mint, True, mono=True)
    line(48, 100, 752, 100, "#30505A")
    text(
        46,
        179,
        "第 283 个 token 才不同" if zh else "Token 283 changed",
        60,
        white,
        True,
    )
    text(
        48,
        239,
        "只交换请求顺序，间隔 5 毫秒"
        if zh
        else "Same inputs, opposite order, 5 ms apart",
        34,
        slate,
    )
    for i, (key, label, c) in enumerate(
        zip(
            ("route", "emission", "token"),
            ("验证路径不同", "每步输出数量不同", "输出 token 不同")
            if zh
            else (
                "Verifier path differs",
                "Tokens per step differ",
                "Output token differs",
            ),
            ("#88BBFF", amber, mint),
        )
    ):
        y = 340 + i * 185
        n = obs["order"][0][key]
        text(46, y, n, 62, c, True)
        text(200, y - 6, label, 40, white, True)
        for j in range(200, 301):
            dot(50 + 7 * (j - 200), y + 45, 2.4, slate)
        x = 50 + 7 * (n - 200)
        line(50, y + 45, x, y + 45, c, 6)
        dot(x, y + 45, 18, navy)
        dot(x, y + 45, 13, c)
    for i in range(200, 301, 20):
        text(50 + 7 * (i - 200), 827, i, 33, slate, anchor="middle", mono=True)
    line(48, 862, 752, 862, "#30505A")
    text(
        48,
        923,
        "输出位置   /   四组对照结果一致"
        if zh
        else "Output position   /   Four paired comparisons",
        32,
        slate,
    )
    save("token-283-mobile" + ("-zh" if zh else ""), 800, 960)


if __name__ == "__main__":
    mobile_trace(False)
    mobile_trace(True)
    divergence()
    divergence(True)
    memory()
    workers()
    deadline()
    deadline(True)
