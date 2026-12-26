# Qwen4 Local Inference Lab

Reproducible research on performance, memory efficiency, and inference correctness for **Qwen4-35B-A3B** across:

- **NVIDIA DGX Spark** (GB10, `sm_121`, 121 GiB unified memory) — vLLM, `seppia`, & `Sparkles` ([Prefill/concurrent comparison](docs/2026-12-10-splash-180-and-sparkles.md))
- **Apple Silicon** (M3 Max 64 GB) — [Splash 1.9.0 scoring compatibility](docs/2026-12-21-numerical-drift.md) and earlier Splash `1.8.0` (`UD-Q4_K_M` + DFlash2 + `--kv-format nvfp4`, [152.2 tok/s benchmark](docs/2026-12-10-splash-180-and-sparkles.md))
- **Cross-Architecture PD Disaggregation** (DGX Spark CUDA → M3 Max Metal) — [`llama.cpp` slot handoff PoC & semantic parity](docs/2026-12-10-cross-arch-pd-disaggregation.md)
- **NVIDIA RTX Blackwell / Consumer 24 GB** (RunPod PRO 6000 `sm_120`, `sz-ws` 4090 D) — `seppia`
- **Windows RTX 4090 Laptop** (16 GB VRAM, 32 GB RAM) — [Strata 256K retrieval](docs/2026-12-21-laptop-256k.md), [Atomic vs Strata on matching weights, llama.cpp baselines and 100K retrieval](docs/2026-12-08-windows-laptop.md)

> [!NOTE]
> This repository stores serving recipes, patches, and benchmark scripts/summaries only—no model weights, draft weights, or credentials.

## Context selection on Strata · 2026-12-26

[共享上下文中联合提问与逐题提问的准确性和成本](docs/2026-12-26-qwen4-state-decisions-zh.md)

Build the PDF from the Markdown and its adjacent PNG with `python3 scripts/render-state-decisions.py`. The renderer uses Weavon’s embedded PDF engine (tested with 0.3.1 on macOS), Python’s standard library, and the Songti SC, Times New Roman and Arial Unicode fonts. The script checks pagination, the figure and Songti font faces before replacing the local PDF in `artifacts/`.

[Joint vs separate decisions across 16 truth combinations](benchmarks/context-selection-v2/README.md) · [1,440 responses](benchmarks/context-selection-v2/requests.jsonl.gz) · [Paired audit](benchmarks/context-selection-v2/audit.py)

[Can a 1,536-token excerpt preserve a revoked permission?](benchmarks/context-selection/README.md) · [Paired requests](benchmarks/context-selection/paired.jsonl) · [Offline audit](benchmarks/context-selection/audit.py)

## Decision head timing · 2026-12-24

[How much latency could a rewrite remove?](docs/2026-12-24-head-cost.md) · [144 request timings, synthetic transfer test and offline audit](benchmarks/head-cost/)

## Expert read-ahead · 2026-12-24

[Read order and the cost of prefetching](docs/2026-12-24-expert-order.md) · [308 measurements, paired audit and charts](benchmarks/expert-order/)

## Prefix recovery · 2026-12-24

[Why a 9,248-token KV match resumed at 4,096](docs/2026-12-24-prefix-resume.md) · [Synthetic traces, offline audit and local replay](benchmarks/prefix-resume/)

## Inference upgrades · 2026-12-21

| Question | Measured result | Reproduce |
|---|---|---|
| [How much room is left on a shared Mac?](benchmarks/splash-headroom/) | Engine budget exceeded 15 GiB while host headroom stayed below 7 GiB. | [121 samples](benchmarks/splash-headroom/samples.csv) |
| [Can every replay pass while decisions change?](docs/2026-12-21-numerical-drift.md) | Both builds repeated 64/64 answers. Across versions, 14 decisions changed. The scoped path restored all 64. | [Splash recipe](recipes/splash-190.md) |
| [How does a 16 GB laptop GPU handle a 256K window?](docs/2026-12-21-laptop-256k.md) | 261,652 input tokens, three ordered markers, 1,653 GPU expert slots released | [Strata recipe](recipes/strata-windows-256k.md) |

[Download the checklist](docs/inference-upgrade-checklist.md) · [Figure publishing guide](docs/figure-delivery.md) · [Bilingual figure gallery](benchmarks/upgrade-figures/README.md) · [Upgrade test guide](docs/inference-regression-methodology.md) · [Score records](benchmarks/splash-numerical-drift/README.md) · [Laptop trials](benchmarks/strata-laptop-256k/README.md)

```sh
python3 -SOB scripts/audit-upgrades.py
python3 -SOB scripts/test_upgrades.py
```

## New experiments on DGX Spark · 2026-12-20

| Question | Finding |
|---|---|
| [Why did a 388 MiB increase lead to a 490 MiB saving?](docs/2026-12-20-sparkles-warmup.md) | Deferred peer warmup, 45 first-token probes and a [paired replay](benchmarks/sparkles-gb10/upgrade/README.md) |
| [Does Qwen4 keep its KV cache when Clef sleeps?](benchmarks/sparkles-gb10/kv-wake/) | The next chat turn reused 1,077 of 1,098 input tokens after wake. |
| [How much memory can an idle dual-model service release?](docs/2026-12-20-elastic-memory.md) | 80.13 to 36.10 GiB at idle, 59.72 GiB after wake |
| [Can greedy output change with arrival order?](docs/2026-12-20-greedy-determinism.md) | A synchronized probe first diverged at token 283 |
| [Can two workers preserve the solo path?](docs/2026-12-20-shared-weight-concurrency.md) | 36/36 concurrent sequences matched in a traced run, 12.13% throughput gain in the release run |

[Protocol and inputs](benchmarks/sparkles-gb10/README.md) · [Launch profiles](recipes/sparkles-gb10.sh) · [Benchmark script](scripts/sparkles.py)

Audit the published figures offline with Python 3.11 or newer.

```sh
python3 -SOB scripts/sparkles.py audit
```

## Directory Layout

- `scripts/` — Serving launch scripts, download helpers, watchdogs, and benchmark harnesses (imported from `spark:~/models/`)
- `recipes/` — Per-engine / per-hardware serving configurations (vLLM, seppia, Splash, Sparkles)
- `benchmarks/` — Standardized throughput, long-context, MTP acceptance, and roleplay quality evaluations
- `docs/` — Architecture notes, `sm_121` kernel findings, and cross-engine comparisons
