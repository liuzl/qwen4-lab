# Qwen4 upgrade figures · 推理升级图集

[Rebuild the figures](../../scripts/plot-upgrades.py) using Python 3.11+, rsvg-convert and a Chinese font such as Hiragino Sans GB or Noto Sans CJK SC. The PNGs have twice the SVG canvas resolution. Open a PNG for a full-size view with fixed typography.

| Figure | English | 中文 |
|---|---|---|
| Projection paths · 投影选路 | [PNG](projection.png) · [SVG](projection.svg) | [PNG](projection-zh.png) · [SVG](projection-zh.svg) |
| Decision matrix · 决策变化矩阵 | [PNG](matrix.png) · [SVG](matrix.svg) | [PNG](matrix-zh.png) · [SVG](matrix-zh.svg) |
| Memory tiers · 分层内存 | [PNG](memory.png) · [SVG](memory.svg) | [PNG](memory-zh.png) · [SVG](memory-zh.svg) |
| Decode by request · 逐次解码速度 | [PNG](decode.png) · [SVG](decode.svg) | [PNG](decode-zh.png) · [SVG](decode-zh.svg) |
| Release checks · 升级验收流程 | [PNG](workflow.png) · [SVG](workflow.svg) | [PNG](workflow-zh.png) · [SVG](workflow-zh.svg) |

## Reading the figures

- [Projection](../../docs/2026-12-21-numerical-drift.md) shows one down projection on Apple9. The axis is enlarged around the two observed prompt lengths. A matching kernel choice here says nothing about subsequent layers.
- [Matrix](../splash-numerical-drift/cases.csv) compares every row with the 1.8.2 reference. The top panel covers IDs 0–31 and the lower panel covers 32–63. Blue and orange mean a changed action and a changed threshold decision. A split cell counts once. Red replaces orange for a new false permit on the 60 graded cases. Gray means agreement, including shared errors.
- [Memory](../strata-laptop-256k/retrieval.json) combines measured start and expanded capacities with a schematic of the backing tiers. Equal box sizes do not imply equal allocations. Arrows show possible reads, not measured traffic.
- [Decode](../strata-laptop-256k/runs.json) uses the C and D processes of each version. Each point is the median of two rates at that position. Multipliers use the unrounded medians. Repetition alone cannot isolate why the rates rose.
- [Workflow](../../docs/inference-upgrade-checklist.md) illustrates a suggested release procedure. Apply the hold rule to any failed preflight check.

```sh
python3 -SOB scripts/audit-upgrades.py
python3 -SOB scripts/plot-upgrades.py
```
