# Apple Silicon Splash 1.8.0 (`nvfp4` KV) vs DGX Spark Sparkles (2026-12-10)

Measured **Qwen4-35B-A3B** on Apple Silicon (**M3 Max, 40-core GPU, 64 GB unified memory**, macOS 27.2.1) after upgrading Homebrew `incoai/tap/splash` to **1.8.0** (`UD-Q4_K_M` + BF16 `mmproj` + `DFlash2`), and compared against **DGX Spark (GB10 `sm_121a`, 121 GiB)** running **Sparkles** (`NVFP4`, continuous batching 1–32).

## 1. M3 Max: Splash 1.7.7 vs 1.8.0 (`int8` and `nvfp4` KV)

Flags: `--max-context 128K --ple-memory 2G --disable-ane --max-concurrent-requests 1` (`prompt=37`, `output=256`, greedy).

| Engine & KV Format | TTFT | Decode | `kv_capacity_tokens` | Memory (`memory_actual`) |
|---|---:|---:|---:|---:|
| Splash `1.7.7` (`int8`) | `84.0 ms` | `102.5 tok/s` | — | ~27.4 GB (`footprint`) |
| Splash `1.8.0` (`int8`) | `72.3 ms` | **`137.7 tok/s`** (`3.8 tok/cycle`) | `2,301,952` | `26.13 GB` |
| Splash `1.8.0` (**`nvfp4`**) | `74.8 ms` | **`152.2 tok/s`** (`4.0 tok/cycle`) | **`3,952,640`** (**+71.7%**) | `26.14 GB` |

Native `--kv-format nvfp4` works out of the box on M3 Max (Apple9), expanding KV slot capacity by **71.7%** while boosting short-context decode to **152.2 tok/s**.

## 2. Cold Prefill on M3 Max vs DGX Spark (Sparkles)

| Workload (`cached=0`) | M3 Max (`Splash 1.8.0`, `nvfp4`) | DGX Spark (`Sparkles`, `NVFP4`) |
|---|---:|---:|
| Short decode (`37` tok) | `74.8 ms` / **`152.2 tok/s`** | `~50 ms` (warm) / `~131 tok/s` (range `99–171`) |
| ~8K cold prefill | `5.09 s` (`7,829` tok, **`1,540 tok/s`**), decode `151.8 tok/s` | **`1.12 s`** (**`6,809 tok/s`**), decode `128 tok/s` |
| ~32K–36K cold prefill | `27.72 s` (`35,529` tok, **`1,282 tok/s`**), decode `149.1 tok/s` | **`4.40–5.86 s`** (`32K`, **`5,196–6,929 tok/s`**), decode `123 tok/s` |
| Context & Concurrency | `128K` / `1` stream | `1M` (`64 GB` NVMe KV disk) / `1–32` continuous batching (`749–817 tok/s` @ c=32) |

### Why Prefill Differs by 4–5× While Single-Stream Decode Is Comparable

- **Decode is memory-bandwidth bound**: M3 Max (~400 GB/s) has higher raw memory bandwidth than GB10 (~273 GB/s), allowing single-stream decode on M3 Max (`149–152 tok/s`) to slightly exceed single-stream `Sparkles` (`~131 tok/s`).
- **Prefill is compute bound**: M3 Max (40-core GPU) peaks at ~28.6–32.8 TFLOPS FP16 with no native FP8/FP4 matrix units, whereas GB10 delivers ~100 TFLOPS BF16, ~200 TFLOPS FP8, and ~500 TFLOPS dense FP4 (1,000 TFLOPS sparse). Non-GEMM overhead in Qwen4 (MoE routing, GDN state scans, QSA sparse indexing, and `--ple-memory 2G` streaming) brings the ~15–17× raw FP4 matrix gap down to **4.0–5.4×** end-to-end prefill speed.
