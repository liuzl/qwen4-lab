# Qwen4 Local Inference Lab

Reproducible research on performance, memory efficiency, and inference correctness for **Qwen4-35B-A3B** across:

- **NVIDIA DGX Spark** (GB10, `sm_121`, 121 GiB unified memory) — vLLM, `seppia`, & `Sparkles` ([Prefill/concurrent comparison](docs/2026-12-10-splash-180-and-sparkles.md))
- **Apple Silicon** (M3 Max 64 GB) — Splash `1.8.0` (`UD-Q4_K_M` + DFlash2 + `--kv-format nvfp4`, [152.2 tok/s benchmark](docs/2026-12-10-splash-180-and-sparkles.md))
- **Cross-Architecture PD Disaggregation** (DGX Spark CUDA → M3 Max Metal) — [`llama.cpp` slot handoff PoC & semantic parity](docs/2026-12-10-cross-arch-pd-disaggregation.md)
- **NVIDIA RTX Blackwell / Consumer 24 GB** (RunPod PRO 6000 `sm_120`, `sz-ws` 4090 D) — `seppia`
- **Windows RTX 4090 Laptop** (16 GB VRAM, 32 GB RAM) — [Atomic vs Strata on matching weights, llama.cpp baselines and 100K retrieval](docs/2026-12-08-windows-laptop.md)

> [!NOTE]
> This repository stores serving recipes, patches, and benchmark scripts/summaries only—no model weights, draft weights, or credentials.

## New experiments on DGX Spark · 2026-12-20

| Question | Finding |
|---|---|
| [Why did a 388 MiB increase lead to a 490 MiB saving?](docs/2026-12-20-sparkles-warmup.md) | Deferred peer warmup, 45 first-token probes and a [paired replay](benchmarks/sparkles-gb10/upgrade/README.md) |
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
