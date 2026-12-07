# DGX Spark (`sm_121a`) Qwen4-35B-A3B Benchmarks (2026-12-07)

Hardware: NVIDIA DGX Spark (GB10, `sm_121a`, 121 GiB unified memory, CUDA 13.0.88).
Both `qwen38-vllm-native-lora` and `gemma4-vllm-native-lora` were retired from TokenFlow and stopped, freeing ~108 GiB available memory.

## 1. `seppia` (`5b4da8e` Round 2) — `UD-IQ4_XS` + `DFlash2` (`kv=seal2`, `--embed-host`)

Requires `patches/seppia-sm121.patch`:
- Add `__CUDA_ARCH_FEAT_SM121_ALL` / `cc == 121` to `up_120a.cu`, `down_120a.cu`, `moe_device.cuh`, `weight_tile.cuh`, `fp8x.cuh`, `device.cpp`.
- Disable `has_clusters` and `has_pdl` on `cc == 121` in `src/gpu/cuda/device.cpp` (prevents `cudaErrorInvalidClusterSize` in L0 tests and `cudaErrorIllegalAddress` in `cudaGraphLaunch`).
- Unit tests: CPU **31/31** (1.04s), GPU L0 **17/17** (117.58s).

| Suite | Config | 2026-12-04 (`0b32b09`) | 2026-12-07 (`5b4da8e`) | Speedup |
|---|---|---:|---:|---:|
| Smoke (`ctx=65536`, Plain) | `--drafter none` | chat 59.7 / code 61.3 tok/s | **chat 68.6 / code 68.6 tok/s** | +15% / +12% |
| Smoke (`ctx=65536`, DFlash2) | `--drafter dflash2` | chat 67.0 / code 85.8 tok/s | **chat 116.9 / code 144.6 tok/s** | **1.74× / 1.69×** |
| Smoke (`ctx=1048576`, DFlash2) | `--ctx 1048576` | chat 65.5 / code 84.1 tok/s | **chat 116.1 / code 155.9 tok/s** | **1.77× / 1.85×** |
| `llm-serving-bench v3.3` (`short,code`, 14 prompts, 256 tok, `--effort low`) | `dflash2` | 58.3 tok/s (12 prompts) | **139.7 tok/s** (3.21 tok/v, TTFT 99.1 ms) | **2.40×** |

Per-category `v3.3` breakdown (`seppia-r2-v3.json`):
- `mt_bench`: 128.6 tok/s (2.86 tok/v, TTFT 99.1 ms)
- `translation`: 143.1 tok/s (3.64 tok/v, TTFT 85.4 ms)
- `summarization`: 119.4 tok/s (2.79 tok/v, TTFT 212.7 ms)
- `qa`: 109.7 tok/s (2.36 tok/v, TTFT 75.5 ms)
- `math_reasoning`: **232.1 tok/s** (6.16 tok/v, TTFT 88.0 ms)
- `rag`: 135.1 tok/s (3.05 tok/v, TTFT 205.4 ms)
- `code (HumanEval)`: **263.7 tok/s** (7.12 tok/v, TTFT 114.7 ms)

## 2. `vllm/vllm-openai:nightly` (2026-12-06, `c0e3533`) — `RadixArk-Qwen4-35B-A3B-NVFP4` + MTP K3

Includes PR #72087 (Triton NVFP4 QSA KV cache on SM11x–12x, no `cake_qsa_nvfp4` needed) and PR #71974 (SM121 skinny GEMM plans).
Config: `--kv-cache-dtype nvfp4 --attention-config.indexer_kv_dtype fp8 --engram-config '{"disk_offload":true}' --speculative-config '{"method":"mtp","num_speculative_tokens":3,"index_share_for_mtp_iteration":true}'`.

| Concurrency / Input | 2026-12-04 (`vllm:qwen4`, FP8 KV) | 2026-12-07 (`vllm:nightly`, NVFP4 KV) | Notes |
|---|---:|---:|---|
| C=1 (`out=512`, `n=8`) | 43.4 tok/s (TTFT 0.13s) | **49.67 tok/s** (TTFT 0.120s, agg 48.6) | **+14.4%** |
| C=4 (`out=512`, `n=8`) | 31.5 / 114.9 tok/s | **33.45 / 116.9 tok/s** (TTFT 0.209s) | +6.2% per-req |
| C=8 (`out=512`, `n=8`) | 25.0 / 159.0 tok/s | **24.55 / 167.4 tok/s** (TTFT 1.253s) | +5.3% agg |
| C=1, `--ctx 30000` (`out=512`, `n=2`) | 44.8 tok/s (2.9s TTFT, 30.4K tok) | **47.80 tok/s** (5.37s TTFT, 57,060.5 tok) | 57K tokens |

### MTP K3 Acceptance Rate (`/metrics` across all 26 requests)
- Total drafts: `5,920` (`17,760` draft tokens)
- Accepted draft tokens: `7,446` (**41.93%** overall, **2.258 tokens/verify step**)
- Per-position acceptance:
  - Position 0: `4,380 / 5,920` (**73.99%**)
  - Position 1: `2,302 / 5,920` (**38.89%**)
  - Position 2: `764 / 5,920` (**12.91%**)
