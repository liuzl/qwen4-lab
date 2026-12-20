"""Render the three bilingual charts with the lab's existing SVG helpers."""

import sys
from pathlib import Path
from audit import ledger, scores, records, mixed, BUILDS

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import plot_sparkles as g

g.OUT = g.DATA / "upgrade"
ink, muted, teal, blue, orange = g.ink, g.muted, g.green, g.blue, g.red
text, rect, line = g.text, g.rect, g.line


def draw(zh):
    def t(en, cn):
        return cn if zh else en

    def frame(n, title, deck, note):
        g.elements.clear()
        rect(0, 0, 1600, 900, g.paper)
        for i, h in enumerate((15, 30, 22, 38, 24)):
            rect(66 + i * 13, 62 - h / 2, 8, h, teal, 3)
        text(147, 74, "QWEN4 LAB", 31, ink, True, mono=True)
        text(
            1532,
            74,
            "DGX SPARK    /    GB10      •      0" + str(n) + "  /  03",
            29,
            muted,
            anchor="end",
            mono=True,
        )
        line(66, 106, 1534, 106)
        text(64, 193, title, 61, ink, True)
        text(68, 251, deck, 33, muted)
        line(66, 797, 1534, 797)
        text(67, 856, note, 30, muted)

    def save(name):
        g.save(name + ("-zh" if zh else ""))

    m = ledger()
    frame(
        1,
        t(
            "How a 388 MiB increase led to a 490 MiB saving",
            "为什么多了 388 MiB，却能省回 490 MiB",
        ),
        t(
            "GPU process memory at readiness, relative to the original build",
            "以旧版就绪时为基准，比较各阶段的 GPU 进程内存",
        ),
        t(
            "The last step also removes work the original build did. Values rounded to the nearest MiB.",
            "最后一步也省掉了旧版已有的开销。图中数值四舍五入到 MiB。",
        ),
    )
    base = 607
    line(72, base, 1528, base, muted, 2)
    text(51, base + 10, "0", 27, muted, anchor="middle")
    height = 0
    vals = [
        m["primary"],
        m["peer"],
        m["allocations"] + m["residual"],
        m["extra"],
        -m["saved"],
        m["extra"] - m["saved"],
    ]
    labs = [
        t("Primary", "主路预热"),
        t("Peer", "第二路预热"),
        t("Other", "其余增量"),
        t("Before", "优化前"),
        t("Skip warmup", "推迟预热"),
        t("After", "优化后"),
    ]
    for j, (v, label) in enumerate(zip(vals, labs)):
        x = 91 + j * 246
        if j in (3, 5):
            height = 0
        a, b = base - height * 0.695, base - (height + v) * 0.695
        c = teal if v < 0 else ink if j == 3 else blue
        rect(x, min(a, b), 183, abs(a - b), c, 5)
        if j < 5:
            line(x + 183, b, x + 246, b, muted, 2, "5 5")
        text(
            x + 91,
            (min(a, b) - 14 if v > 0 else max(a, b) + 42),
            f"{v:+.0f}".replace("-", "−"),
            40,
            c,
            True,
            "middle",
            True,
        )
        text(x + 91, 765, label, 32, ink, True, "middle")
        height += v
    save("warmup")
    frame(
        2,
        t("Two changes moved the first token", "两个改动都影响了首个 token"),
        t(
            "Token IDs for three 3,586-token prompts. Each cell repeated three times with zero cache hits.",
            "三个 3,586 token 的输入。每格独立重放三次，前缀命中均为零。",
        ),
        t(
            "Green matches the baseline. Red differs. Only the last row also matched all five leading logits.",
            "绿色与旧版一致，红色表示不同。只有最后一组同时复现了旧版前五名的分数。",
        ),
    )
    matrix = scores()
    for x, label in zip(
        [72, 485, 782, 1062, 1342],
        [t("Last chunk", "末段长度"), t("Core NVFP4", "新预填充路径"), "A", "B", "C"],
    ):
        text(x, 323, label, 31, muted, True, "start" if x == 72 else "middle")
    for j, (label, mode) in enumerate(
        [
            (t("Baseline · 50", "旧版 · 50"), "—"),
            ("1", "ON"),
            ("1", "OFF"),
            ("50", "ON"),
            ("50", "OFF"),
        ]
    ):
        y = 345 + 85 * j
        text(72, y + 49, label, 36, ink, True)
        text(485, y + 49, mode, 33, muted, True, "middle", True)
        for k, v in enumerate(matrix[j]):
            eq = v == matrix[0][k]
            x = 782 + 280 * k
            rect(
                x - 133,
                y,
                266,
                72,
                ink if j == 0 else "#CDEDE1" if eq else "#F9DAD0",
                6,
            )
            text(
                x,
                y + 50,
                v,
                40,
                g.white if j == 0 else teal if eq else "#9B341D",
                True,
                "middle",
                True,
            )
    save("first-token")
    frame(
        3,
        t("Speed and memory across four builds", "四个版本的吞吐和空闲内存"),
        t(
            "Two mixed windows per build. Only the first and last rows form the final paired comparison.",
            "每版两轮混跑。首行和末行是最终对照，中间两行来自此前实验。",
        ),
        t(
            "Each window generated 4,480 tokens. All 24 decisions per build were correct and on time.",
            "每轮生成 4,480 个 token。每个版本的 24 条决策均正确且按时返回。",
        ),
    )
    text(68, 327, t("Build", "版本"), 30, muted, True)
    text(514, 327, t("Pooled tokens/s", "合计 token/s"), 30, muted, True)
    text(
        1015, 327, t("Idle MiB vs. baseline", "空闲内存相对旧版的差值"), 30, muted, True
    )
    data = [mixed(records(k + "-mix")) for k in BUILDS]
    line(1120, 353, 1120, 761, muted, 2)
    labels = [
        t("Baseline", "旧版"),
        t("Merged", "合并版"),
        t("Shared indexes + parity", "共享索引并恢复一致性"),
        t("Deferred warmup", "推迟第二路预热"),
    ]
    for i, d in enumerate(data):
        y = 403 + i * 100
        color = teal if i == 3 else ink
        text(68, y + 10, labels[i], 33, color, True)
        rect(514, y - 15, d["tps"] * 1.14, 26, teal if i == 3 else blue, 4)
        text(978, y + 10, f'{d["tps"]:.2f}', 35, color, True, "end", True)
        v = d["idle"] - data[0]["idle"]
        if v:
            rect(
                1120 + min(0, v * 0.30),
                y - 15,
                abs(v * 0.30),
                26,
                orange if v > 0 else teal,
                4,
            )
        text(
            1528,
            y + 10,
            str(0) if not v else f"{v:+}".replace("-", "−"),
            34,
            color,
            True,
            "end",
            True,
        )
    save("four-builds")


if __name__ == "__main__":
    for zh in (False, True):
        draw(zh)
