# Qwen4 on a 16 GB RTX 4090 Laptop GPU

Windows 11, RTX 4090 **Laptop** GPU, 16 GB VRAM, 32 GB system RAM, driver 596.49, Unsloth Qwen4-35B-A3B UD-IQ4_XS. Single request at a time. Tested 2026-12-08.

The first seppia v0.6.2 attempt stopped loading at layer 37 of 40 with 662 MiB host RAM available for pinned expert offload. llama.cpp b13059 served the same GGUF using memory-mapped PLE and a dynamic expert cache (46.58 tok/s on the original warm tuning request). Strata's CUDA 13 GGUF executable 0.1.75.1 used a converted trunk, the original second shard and a separate IQ4_NL MTP head.

## Atomic vs Strata on the same UD-IQ4_XS weights

Atomic returned the first token sooner on all four first reads of a code excerpt. Strata returned it sooner on all four rereads. Each row below gives the median of four requests per engine on the same laptop.

| Input | Atomic TTFT (s) | Strata TTFT (s) | Atomic decode (tok/s) | Strata decode (tok/s) |
|---|---:|---:|---:|---:|
| First read of a 14,996-token file in the process | 16.54 | 23.56 | 81.94 | 98.35 |
| Reread of that file in the same process | 11.20 | 4.66 | 93.75 | 135.65 |
| Short Chinese question (29 tokens) | 0.31 | 0.15 | 72.37 | 90.10 |

Atomic used [strata-poly at d4e2ec90f](https://github.com/AtomicBot-ai/atomic-engine/tree/d4e2ec90f87d777a64dcc22fd2f2c6f2330edfb8), built with CUDA 12.8 for sm_89 and q4_lite. It read the original Unsloth shards directly and used their embedded MTP head. Strata 0.1.75.1 used a trunk and an IQ4_NL draft head converted from the same first shard, with PLE mapped from the same second shard. SHA-256 of the first shard was `513d029c8c267ee07c9d6742dd9958629bb73d4046604524ce3a6734b813120c` (before the Dec 7 MTP update); the second was `419b93856e79a6f2338160d98d3b6b75042c57786af92c3010405b7b808dc4b4`.

We started four processes sequentially: Atomic, Strata, Strata, Atomic. The first pair received `short,code,tar,code,tar,short`; the second pair received `short,tar,code,tar,code,short`. Each process had the GPU to itself. Both received the same frozen token IDs through their native pipes, with a 32,768-token limit, greedy decoding, seed 42 and at most 192 generated tokens. Atomic used `--window 2 --prompt-cache 0 --conversation-cache-mib 0`; Strata used the recipe below with MTP and `--spec 2 --prompt-cache 0`. TTFT starts at request submission after engine readiness. All 24 DONE records report zero reused prefix tokens.

Across individual rereads, Atomic took 7.82–13.73 s and Strata took 2.97–6.35 s. First read denotes the first encounter in that process. The OS file cache was not flushed and GPU clocks and power were not fixed. Natural output lengths varied; this test measured latency and throughput and did not score answer quality. [Per-request measurements and engine DONE lines](../benchmarks/windows-4090-laptop/iq4-matched.json) · [Exact input text and token IDs](../benchmarks/windows-4090-laptop/inputs.json.gz).

## Same prompts, same order

After a short Chinese warm-up question, each engine read two different CPython excerpts, then reread the first. Each code prompt contained 14,996 tokens. Greedy decoding, seed 42, maximum 192 output tokens, 32,768-token context. Times start after engine readiness. Strata's clock starts with prepared token IDs on a native pipe; llama.cpp's includes loopback HTTP and tokenization. Throughput comes from each engine's own timers.

| Request | First token, llama.cpp / Strata + MTP (s) | Decode, llama.cpp / Strata + MTP (tok/s) |
|---|---:|---:|
| First zipfile | 34.86 / 23.95 | 40.5 / 93.0 |
| First tarfile | 25.55 / 24.63 | 41.0 / 93.0 |
| Repeat zipfile | 25.81 / 6.36 | 42.0 / 99.7 |

Both engines reported zero reused prompt tokens. With file order reversed in a new Strata process, first reads still took 21–26 s and rereads about 6.6 s. One previously unseen combination of already-read spans took 6.69 s, with all 14,996 tokens processed. The experiment did not isolate file paging, expert locality or PLE lookups.

## MTP ablation and 100K retrieval

Four fresh processes ran in on/off/off/on order. Both settings retained suffix lookup, an automatic expert cache and `--spec 2`. Removing the MTP head frees VRAM for more experts. On four first-read code requests per setting, median decode rose from 69.2 to 93.0 tok/s with MTP; median first-token time went from 22.16 to 24.29 s. Several code answers hit the length cap. These timings do not establish equal answer quality.

One separate run with a 131,072-token limit retrieved the identifier placed around token 46,000 of a 100,000-token prompt. First token took 125.39 s, prefill 798 tok/s; 1,078 MiB system RAM remained at completion. The answer used only 11 tokens including the end marker, too short to estimate sustained generation speed.

## Replay on Windows

Use PowerShell, two original GGUF shards, a fresh working directory and a Python 3.12 environment. Supply absolute paths. Get the [Strata v0.2.28 release](https://github.com/Niko1221/Strata/releases/tag/v0.2.28), specifically `strata-q4-lite-0.1.75.1-windows-x86_64-cuda-cuda13.tar.gz` (SHA-256 `09c07620d847c1baa2b82956fbd83fad15fd3d1831e06f42c0945c7934c5ab10`). Extract the archive with its DLLs; use **strata.exe** inside. Clone the matching source tag for its conversion tools. Allow about 22 GiB beyond the original shards. See the [upstream conversion notes](https://github.com/Niko1221/Strata/blob/v0.2.28/docs/QWEN4_35B.md).

From the lab repository root:

```powershell
$shard = 'D:\models\Qwen4-35B-A3B-UD-IQ4_XS-00001-of-00002.gguf'
$work = 'E:\qwen4-converted'
New-Item -ItemType Directory -Force $work
py -3.12 -m venv .venv
$python = (Resolve-Path .venv\Scripts\python.exe).Path
& $python -m pip install numpy gguf safetensors tokenizers regex
git clone --depth 1 --branch v0.2.28 https://github.com/Niko1221/Strata.git strata-source
$common = @{Shard1=$shard; Work=$work; Python=$python; Strata='E:\strata-bin\strata.exe'}
.\recipes\windows-4090-laptop.ps1 @common -Action prepare -Source .\strata-source
.\recipes\windows-4090-laptop.ps1 @common -Action strata -Order 'short,code,tar,code,short'
```

Pass the order as a **quoted comma-separated string** when invoking the script directly in PowerShell. For the other historical runs use the following orders:

| Series | MTP | Order |
|---|---|---|
| ab2-on1 | on | short,code,tar,code,short |
| ab2-off1 | off (`-NoMtp`) | short,code,tar,code,tar,short |
| ab2-off2 | off | short,tar,code,tar,code,short |
| ab2-on2 | on | short,tar,code,tar,code,short,mixed |
| strata-100k | on | 100k |

For llama.cpp, launch the b13059 Windows CUDA server with the recipe, then issue requests from a second shell. Stop the server before starting Strata so both engines can use the GPU exclusively.

```powershell
.\recipes\windows-4090-laptop.ps1 -Action llama -Shard1 $shard -Llama 'E:\llama\llama-server.exe'
# Second shell, from the repository root
py -3.12 scripts\windows-replay.py --base http://127.0.0.1:18102 --order short,code,tar,code,short
```

[Per-request results](../benchmarks/windows-4090-laptop/results.json) preserve original engine timings. `ab2-llama` is the matched HTTP series; `llama-local` and `strata` are the earlier 32K trials, and `llama` used an SSH-forwarded client. For llama.cpp, the original collector did not preserve the finish reason (`null`). TTFT is in seconds, memory in MiB. [Frozen inputs](../benchmarks/windows-4090-laptop/inputs.json.gz) include the exact text and token IDs, with standard-library excerpts from CPython 3.15.2 distributed under the [CPython license](../benchmarks/windows-4090-laptop/CPython-LICENSE.txt). [Original community experiment](https://github.com/wiseaser/qwen4-35b-on-8gb-vram-80toks).
