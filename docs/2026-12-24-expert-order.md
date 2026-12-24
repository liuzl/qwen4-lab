# Reading the same experts in a different order

On a 64 GiB M3 Max, a fixed 2 GiB expert cache held 936 slots for 10,240 layer-specific experts. We tested a simple question in an isolated Clef-2 adapter for Splash. Which missing experts should the engine fetch while the GPU is still working on the preceding layer?

## A ranking learned from 18 synthetic prompts

For each of 40 layers, count how many calibration prompts used each of 256 experts. A hundred routes to one expert in a prompt earn one vote. Sort by descending count, breaking ties by source order. At runtime skip resident experts and leave the router, slot budget and eviction policy alone.

[![Median prefetch utilization rises from 61.68% to 91.39% at a fixed budget.](../benchmarks/expert-order/useful.svg)](../benchmarks/expert-order/useful.png)

| Held-out policy | Resident hits | Useful prefetches | Logical GiB | Elapsed ms | Paired bytes saved | Paired time saved |
|---|---:|---:|---:|---:|---:|---:|
| Expert ID | 9.38% | 61.68% | 12.99 | 770.74 | — | — |
| Two bands | 9.38% | 86.98% | 11.53 | 743.92 | 11.76% | 0.94% |
| Frequency | 9.39% | 91.39% | 11.24 | 733.57 | 13.10% | 3.71% |

The first four columns are medians. The final two compare each of 24 cases with its own baseline before taking the median. Frequency won on time in 20 cases. Resident hit rates hardly moved. Operating system file caching and overlap with computation both matter when interpreting source bytes.

## The regression that changed the implementation

A later version stored one unsigned byte per ID, plus a versioned header, model fingerprint and checksum. The 10,395-byte file expands to roughly 40 KiB of 32-bit IDs. The payload contains no model weights. The loader checks the target, dimensions and every permutation before accepting a table. The original order remains available when the table is absent or invalid.

[![Before the cutoff, long prompts read 7.42% fewer logical bytes but took 8.29% longer.](../benchmarks/expert-order/tradeoff.svg)](../benchmarks/expert-order/tradeoff.png)

With precomputed ranking, six of eight long pairs got slower. The follow-up kept original order above 512 prefill rows. On short inputs 44 of 48 pairs got faster, with a median latency reduction of 5.11%. The 2% observed difference on long inputs is consistent with run variability on the same path. Neither the threshold nor the table has been validated across tasks or models.

A separate Qwen4 GGUF configuration on the same machine loaded every expert into memory and bypassed this path. Check which path is active before adding a profile.

[CSV files, exact pairing rules, audit and figure generator](../benchmarks/expert-order/)
