# Cross-Architecture PD Disaggregation PoC: DGX Spark (CUDA) → M3 Max (Metal) (2026-12-10)

Evaluated **Prefill-Decode (PD) disaggregation** for **Qwen4-35B-A3B** across two heterogeneous machines:

- **P-node**: DGX Spark (GB10, `sm_121a`, Linux CUDA), running `llama-server` (`d521ac5`, built with `-DCMAKE_CUDA_ARCHITECTURES=native` → `121a-real`; note that `120` maps to `120a` and fails with `no kernel image` on `sm_121`) on `UD-IQ4_XS`.
- **D-node**: Apple M3 Max (64 GB, macOS Metal), running Homebrew `llama-server` `1.1.1` (`build 12977`) on `UD-Q4_K_M`.
- **Shared KV config**: `--load-mode mmap --lazy-mode on -fa on -ctk q8_0 -ctv q8_0 -c 32768 -np 1 --slot-save-path ...`.

## 1. End-to-End Handoff Measurements

State handoff used `llama-server`'s `POST /slots/0?action=save` → `scp` over Tailnet/LAN → `POST /slots/0?action=restore`:

| Metric | **8K Context (`7,808` tokens)** | **24K Context (`23,508` tokens)** |
|---|---:|---:|
| P prefill (DGX Spark) | `3,457.0 ms` (`2,258.6 tok/s`) | `8,945.4 ms` (`2,627.9 tok/s`) |
| Slot `save` (DGX Spark) | `127.6 ms` (`469.9 ms` w/ SSH) | `404.9 ms` (`747.9 ms` w/ SSH) |
| **Serialized state size** | **`305.07 MB`** | **`519.41 MB`** |
| **Network transfer (`scp`)** | **`3.44 s`** (`88.56 MB/s`) | **`5.52 s`** (`94.09 MB/s`) |
| Slot `restore` (M3 Max) | **`45.3 ms`** (`58.2 ms` HTTP) | **`66.7 ms`** (`67.4 ms` HTTP) |
| D cache hit (M3 Max) | `7,804 / 7,808` (**99.95%**) | `23,504 / 23,508` (**99.98%**) |
| D decode (M3 Max, `128` tok) | `55.9 tok/s` | `56.1 tok/s` |

## 2. State Size Model & Break-Even Analysis

Fitting the 8K and 24K `q8_0` slot sizes yields:
- **Fixed baseline (`0` tokens)**: **`~198.5 MB`** (dominated by 30 GDN recurrent state layers + slot metadata).
- **Per-token slope**: **`~13.65 KB/token`** (10 QSA sparse-attention layers).
- **Projected `128K` (`131,072` tokens) state**: **`~1.99 GB`** (`~21.2 s` over a `94 MB/s` link).

Even comparing the fastest native engines on each host (`131 tok/s` `Sparkles` on GB10 vs `152 tok/s` `Splash 1.8.0` on M3 Max, a `+21 tok/s` decode delta):
- At **24K** (`5.52 s` transfer), a single request must generate **`> 5,200` tokens** continuously to break even on network transfer time.
- At **128K** (`~21.2 s` transfer), break-even requires **`> 20,000` generated tokens**.

Thus, over consumer `~90 MB/s` links, cross-machine PD disaggregation is a net slowdown for normal workloads; it only pays off over multi-GB/s fabrics (10–25+ Gbps / RDMA) or when the P-node is saturated by concurrent prefills.

## 3. Semantic Parity Check (7.6K Needle + Arithmetic, `temperature=0`)

Embedded a needle (`launch_code: 7391-OMEGA`, `backup_port: 19482`) at the midpoint of a `7,682`-token prompt followed by a JSON + arithmetic instruction (`7+3+9+1+10 = 30`, raw `/completion` endpoint):

- **A — DGX Spark local (`UD-IQ4_XS` CUDA)**: `{"launch_code": "7391-OMEGA", "backup_port": 19482, "code_sum": 30}` (`42` tokens, clean EOS).
- **C — Spark P → M3 Max D (`UD-Q4_K_M` Metal, `cache_n=7,678/7,682`)**: `{"launch_code": "7391-OMEGA", "backup_port": "19482", "code_sum": 30}` (`42` tokens, clean EOS — exact fact recall and arithmetic preserved across OS, GPU vendor, and weight quantization).
- **B — M3 Max local (`UD-Q4_K_M` Metal)**: miscomputed `code_sum: 23` and looped to the 256-token cap on the un-templated prompt.

Inheriting the P-node's CUDA-computed KV+GDN state preserved full semantic fidelity on the Metal D-node.
