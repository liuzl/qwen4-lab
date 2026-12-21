# How a 388 MiB regression led to a 490 MiB saving

*Qwen4-35B-A3B on one DGX Spark · CUDA 13.5 · [Data and reproduction](../benchmarks/sparkles-gb10/upgrade/README.md)*

A second worker in our Sparkles fork can take one greedy request while the primary is busy. When I looked at its startup trace, I found a **493 MiB** step building CUDA graphs for batched verification. Which requests could reach those graphs?

The dispatcher reserves that worker for one job at a time. We could defer the batched graphs and leave their on-demand construction intact. The next build started **490 MiB lighter**. That exceeded the entire memory regression I had set out to explain.

[![At readiness, warmup added 189 MiB on the primary and 167 on the peer. Other changes added 32. Deferring peer batch warmup removed 490.](../benchmarks/sparkles-gb10/upgrade/warmup.svg)](../benchmarks/sparkles-gb10/upgrade/warmup.png)

## Follow the process across startup

We serve Qwen4 generation and Clef-2 decisions together. Both use a disk-backed lookup table. The decision engine can release private allocations when idle. The earlier [elastic memory experiment](2026-12-20-elastic-memory.md) explains the large drop from 80 to 36 GiB. This investigation starts **after** that change.

The first upstream merge added 903 MiB at idle. Sharing immutable output indexes between workers and restoring the earlier prefill behavior cut 515 MiB. We also stopped allocating a Q2 head for the decision engine, which only needs hidden states. After Clef released memory, 388 MiB remained unexplained. The same gap was visible at readiness, when Clef was still resident.

I sampled GPU process memory at each warmup boundary. Both workers live in one process, so each row below subtracts its own entry reading from its exit reading.

| Warmup interval | Baseline MiB | Shared-index build MiB | Change |
|---|---:|---:|---:|
| Primary | 2,137 | 2,326 | +189 |
| Greedy peer | 820 | 987 | +167 |
| Total | 2,957 | 3,313 | **+356** |

The [allocation ledger](../benchmarks/sparkles-gb10/upgrade/allocations.json) adds another 31.17 MiB after adjusting for shared tables. That leaves 0.83 MiB between our estimate and whole-MiB process readings. The phase samples locate growth in time. They cannot attribute every byte to a particular CUDA call.

On the peer, the batch phase grew from 428 to 493 MiB. Its **increase** was only 65 MiB. Its **total cost** was the opportunity. The [five-line change](https://github.com/liuzl/Sparkles/commit/33e519bae477648059fd6df76754838936e0f835) skips two warmup paths on the disk-backed greedy peer. The primary still warms batched graphs. A scheduler that later routes batches to the peer could pay a first-use latency cost.

## A faster build changed the first token

The same upgrade also changed three greedy completions. Each prompt started with a different digit followed by 512 repetitions of the weekdays. We asked for one output token. The old build chose IDs 16, 16 and 17. The merged build chose 17, 17 and 16.

An exact prefix checkpoint on a 3,586-token prompt moved the last prefill chunk from 50 tokens to one. The new core NVFP4 path also changed the arithmetic. We varied both settings. We rejected prefix hits, including hits from a separate radix lookup. Each of the 15 cells below represents three runs in shuffled order.

[![Disabling core NVFP4 alone restores one of three outputs. The old tail alone restores two. Together they match all three.](../benchmarks/sparkles-gb10/upgrade/first-token.svg)](../benchmarks/sparkles-gb10/upgrade/first-token.png)

The diagnostic build recorded the selected ID, then recomputed the full vocabulary projection from the same hidden vector. Its highest score agreed with the selected ID in all 45 requests. On prompt A the baseline favored ID 16 by 0.310 logit units. The merged build favored ID 17 by 0.208. Restoring both settings reproduced the recorded top five IDs and scores for all three prompts. We kept stable greedy scheduling and disabled the new core NVFP4 prefill path. Other quantized paths, including the KV cache, stayed enabled.

This choice cost some prefill speed. Median elapsed time for the three single-token probes went from 446.51 ms in the merged build to 486.98 ms with the compatibility changes. Three repetitive prompts cannot establish a general model-quality effect.

## What survived the wider replay?

The final candidate matched the original solo text digests in 68 requests spanning 1,023 to 16,384 input tokens. They included Chinese inventory records, Python and an English ledger. All 14 prompts had a real prefix hit somewhere in the run. Only **9 of 14** immediate repeats hit. In a second test with 256 output tokens we observed simultaneous execution in all nine pairs. These checks cover returned text and token counts, not every internal token ID.

[![Four builds compared by pooled generation rate and idle process memory relative to the baseline.](../benchmarks/sparkles-gb10/upgrade/four-builds.svg)](../benchmarks/sparkles-gb10/upgrade/four-builds.png)

For the final uninstrumented comparison, two clients each generated seven replies of 320 tokens per window. Twelve synthetic decisions arrived during each window, starting with Clef released. We counted a decision only if its answer and usage matched the reference within five seconds.

| Matched comparison | Original | Final candidate |
|---|---:|---:|
| Window 1 / 2, tokens/s | 229.79 / 224.37 | 258.36 / 270.06 |
| 8,960 tokens ÷ combined seconds | 227.04 | 264.08 |
| Correct decisions on time | 24/24 | 24/24 |
| Slowest decision | 4.16 s | 3.17 s |
| Before first window, MiB | 36,938 | 36,837 |
| At readiness, MiB | 61,107 | 61,005 |

The **16.3%** throughput gain belongs to the complete upgrade. The two intermediate builds in the figure came from earlier runs. The direct evidence for deferred warmup is the memory change. Two sequential windows per build do not establish a long-run rate or a tail-latency guarantee. The subsequent [release](https://github.com/liuzl/Sparkles/commit/4c3031e90d49a428c7f513ab43e333e9befb5bc9) also tightened model validation on the tokenization endpoint. The table reports the candidate measured before that interface fix.

One useful question for the next upgrade is simple. For each graph we build before the first request, which request can the dispatcher actually send to it?
