# Qwen4 Local Inference Lab

Reproducible serving recipes, engine build notes, and measured benchmarks for **Qwen4-35B-A3B** across:

- **NVIDIA DGX Spark** (GB10, `sm_121`, 121 GiB unified memory) — vLLM, `seppia`, & `Sparkles` ([Prefill/concurrent comparison](docs/2026-12-10-splash-180-and-sparkles.md))
- **Apple Silicon** (M3 Max 64 GB) — Splash `1.8.0` (`UD-Q4_K_M` + DFlash2 + `--kv-format nvfp4`, [152.2 tok/s benchmark](docs/2026-12-10-splash-180-and-sparkles.md))
- **Cross-Architecture PD Disaggregation** (DGX Spark CUDA → M3 Max Metal) — [`llama.cpp` slot handoff PoC & semantic parity](docs/2026-12-10-cross-arch-pd-disaggregation.md)
- **NVIDIA RTX Blackwell / Consumer 24 GB** (RunPod PRO 6000 `sm_120`, `sz-ws` 4090 D) — `seppia`
- **Windows RTX 4090 Laptop** (16 GB VRAM, 32 GB RAM) — [Atomic vs Strata on matching weights, llama.cpp baselines and 100K retrieval](docs/2026-12-08-windows-laptop.md)

> [!NOTE]
> This repository stores serving recipes, patches, and benchmark scripts/summaries only—no model weights, draft weights, or credentials.

## Directory Layout

- `scripts/` — Serving launch scripts, download helpers, watchdogs, and benchmark harnesses (imported from `spark:~/models/`)
- `recipes/` — Per-engine / per-hardware serving configurations (vLLM, seppia, Splash)
- `benchmarks/` — Standardized throughput, long-context, MTP acceptance, and roleplay quality evaluations
- `docs/` — Architecture notes, `sm_121` kernel findings, and cross-engine comparisons
