# Qwen4 Local Inference Lab

Reproducible serving recipes, engine build notes, and measured benchmarks for **Qwen4-35B-A3B** across:

- **NVIDIA DGX Spark** (GB10, `sm_121`, 121 GiB unified memory) — vLLM & `seppia`
- **Apple Silicon** (`yutu`, M3 Max 64 GB) — Splash (`UD-Q4_K_M` + DFlash2)
- **NVIDIA RTX Blackwell / Consumer 24 GB** (RunPod PRO 6000 `sm_120`, `sz-ws` 4090 D) — `seppia`
- **Windows RTX 4090 Laptop** (16 GB VRAM, 32 GB RAM) — [Atomic vs Strata on matching weights, llama.cpp baselines and 100K retrieval](docs/2026-12-08-windows-laptop.md)

> [!NOTE]
> This repository stores serving recipes, patches, and benchmark scripts/summaries only—no model weights, draft weights, or credentials.

## Directory Layout

- `scripts/` — Serving launch scripts, download helpers, watchdogs, and benchmark harnesses (imported from `spark:~/models/`)
- `recipes/` — Per-engine / per-hardware serving configurations (vLLM, seppia, Splash)
- `benchmarks/` — Standardized throughput, long-context, MTP acceptance, and roleplay quality evaluations
- `docs/` — Architecture notes, `sm_121` kernel findings, and cross-engine comparisons
