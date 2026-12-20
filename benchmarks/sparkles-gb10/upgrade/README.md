# Reproduce the warmup and first-token study

[Report](../../../docs/2026-12-20-sparkles-warmup.md) · [Data audit](../../../scripts/upgrade/audit.py) · [Replay client](../../../scripts/upgrade/replay.py)

Run from the qwen4-lab root. Python 3.11+ and the standard library suffice for the audit. Plotting additionally uses rsvg-convert and the fonts listed in the [parent guide](../README.md).

```sh
python3 -SOB scripts/upgrade/audit.py
python3 -B scripts/upgrade/plot.py
```

## Versions and measurements

Use clean copies of the [Sparkles fork](https://github.com/liuzl/Sparkles). The public revisions below are ancestors of the deploy/spark branch. Set SPARKLES_CORE_NVFP4_PREFILL explicitly before launching each build.

| Label | Revision or reconstruction | Core NVFP4 |
|---|---|---|
| base | d0f3fe6078c17a7e851a488f7dc71796c3771ffc | old implementation |
| next | f00880e plus [reverse integration patch](../../../patches/gb10-before-sharing.patch), tree 96f183b32df5f6511c6ff2b1f48c9f9e3d629bcf | 1 |
| lean | f00880e5e5f730624a51fed92ae45c6fa87c940a | 0 |
| deferred | 33e519bae477648059fd6df76754838936e0f835 | 0 |

The matched pair is base-mix and deferred-mix. early-base-mix is the original comparison for next. Keep both baselines. All mixed rates here use 8,960 divided by the sum of two window durations. The older parent experiment used the arithmetic mean. Each mixed record includes 14 returned text digests, 12 decision verdicts and a polling count of simultaneous activity. The audit verifies these against the published [solo references](../solo.json) and recorded decision checks. Raw decision answers are not included. Live replay checks them against [reference hashes and token counts](../decisions.json).

The 68-request files use the build label alone. The long files contain six 256-token solo replies and nine paired trials each. A repeated request counts as a hit only when cached is positive. The client polls at 15 ms in the wide run and 10 ms in the longer pairs. Extra queueing and short overlaps can escape sampling.

[profile.txt](profile.txt) contains process MiB at phase boundaries. [memory.json](memory.json) contains ready and post-wide readings. [allocations.json](allocations.json) records next minus base allocations for generation. The ledger subtracts two transposed pools, the seven [shared index allocations](pruned.txt) and packed Q2 codes and metadata. The Q2 workspace remains private. All readings refer to the same unified memory pool. Never add process readings to system memory usage.

## Live replay on a dedicated idle GB10

Use the weights, tokenizer, sidecar, PLE and CUDA 13.5 setup in the [parent guide](../README.md). No model files or production settings are distributed. From qwen4-lab, export LAB to its absolute path. In a disposable Sparkles checkout select one revision above. Only for next, run `git apply --index "$LAB/patches/gb10-before-sharing.patch"` from f00880e and check `git write-tree`. Build and launch in that checkout.

```sh
make -j4 build/sparkles_server
export SPARKLES_CLEF_DIR=/path/to/prepared-clef
export SPARKLES_CORE_NVFP4_PREFILL=0  # use 1 for next
export KV_DIR="$(mktemp -d)/kv"
IDLE_SECONDS=6 bash "$LAB/recipes/sparkles-gb10.sh" elastic
```

Use a new empty KV directory for every start. Leave OS file cache intact. In a second terminal run the first command on one fresh process, then the last two on another fresh process with the same settings. Set SERVER_PID to that process's PID. Use only your own local test instance. The 6 s release timer accelerates tests. The deployed configuration used 60 s.

```sh
python3 -B scripts/upgrade/replay.py wide > wide.jsonl
python3 -B scripts/upgrade/replay.py mixed --pid "$SERVER_PID" > mixed.jsonl
python3 -B scripts/upgrade/replay.py overlap > overlap.jsonl
```

The client checks the baseline on completion. next deliberately differs on the three single-token probes. Compare their digests separately. The historical wide runs for base and lean used [profile_warmup.py](../../../scripts/upgrade/profile_warmup.py) before compiling, which adds NVIDIA process samples to startup. Run it only on a disposable source copy. The matched mixed pair used uninstrumented binaries.

## Score probes

Use separate clean base and reconstructed next copies. Run `python3 "$LAB/scripts/upgrade/instrument.py" --cold` in each before compiling. The patch disables both direct and radix reuse and prints synthetic top-five records to stderr. Do not use diagnostic builds for serving or timing. On next, leave TEST_OLD_TAIL unset for next and compat, or set it to 1 for legacy and legacy32. Use core NVFP4 for next and legacy only. Restart between settings. Run `python3 -B scripts/upgrade/replay.py scores` for each.

[scores.json](scores.json) pairs each HTTP record with the matching SCORE line. The order is ABC, CAB, BCA. One repeat block per configuration gives nine requests. Each row contains the selected ID, five recomputed ID/logit pairs, a text digest and usage. The historical one-token-tail runs bypassed direct reuse and reported zero radix hits. We disabled both lookup paths explicitly for the 50-token tail after observing radix hits in an exploratory pass. The reproduction script disables both throughout.
