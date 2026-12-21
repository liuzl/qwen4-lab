# Two greedy workers sharing Qwen4 weights on GB10

Serializing greedy generation made the [arrival-order test](2026-12-20-greedy-determinism.md) pass. It also left a second request waiting while the first generated 320 tokens. We wanted to know how much of that wait could be removed while keeping the same single-user verification path.

A second Qwen4 execution instance borrowed the primary's read-only weights. On our mixed workload, **mean throughput rose from 232.23 to 260.41 output tokens/s**. Ready GPU process memory rose by 4,116 MiB. The more noticeable change was how quickly the second request could start.

## What each worker owns

| Shared resources | Private resources per worker |
|---|---|
| Backbone tensors, embeddings, output weights, MTP weights, resident PLE | CUDA streams and graphs, KV pages, speculative drafter, scheduler and prefix checkpoints |

Both workers run their own slot zero. The primary also handles Clef-2 decisions. The dispatcher reserves the second worker at submission time. Our first attempt read scheduler counters alone. Two arrivals five milliseconds apart could both see the primary as idle before its first prefill completed.

The second worker accepts one additional unsteered text-only greedy request when the primary is busy. The limits are 8,192 input tokens and 4,096 requested output tokens. The primary handles images, steering, longer requests and ordinary sampling. Cache state is local. Neither worker can assume the other has a prior turn cached. Both share the same GPU and failure domain.

## Two runs with different measurement goals

The release comparison used [5702916](https://github.com/liuzl/Sparkles/commit/5702916ba297fea6ab7485f3c234d67df0649c00), first with the peer enabled and then disabled. Each configuration ran two consecutive windows on one warmed process. Two clients generated seven consecutive 320-token completions each. Twelve decisions were scheduled independently from 250 ms onward, every 750 ms. Models stayed resident. The comparison includes prompt work, queueing and decode.

| Release build | Window 1 | Window 2 | Matched decisions | Longest decision |
|---|---:|---:|---:|---:|
| Serial | 232.18 tok/s | 232.28 tok/s | 24/24 | 157 ms |
| Dual | 259.88 tok/s | 260.93 tok/s | 24/24 | 223 ms |

The two configurations each matched all 28 mixed outputs and eight arrival-order probes against solo text digests. The speedup was **12.13%**. Each configuration has only two windows. This is a short-run result, with no claim about sustained saturation.

[![Median time to first token fell from 1,322 to 56 ms. The largest token gap rose from 157 to 254 ms.](../benchmarks/sparkles-gb10/figures/workers.svg)](../benchmarks/sparkles-gb10/figures/workers.png)

A separate instrumented run reversed the order. Both configurations matched all 36 concurrent outputs token by token. Across the 28 mixed requests per configuration, median time from scheduler enqueue to first generated token fell from **1,322 to 56 ms**. The longest observed gap between generated tokens grew from **157 to 254 ms**. These timings exclude the network. A user can get an earlier start and still encounter a longer pause mid-answer.

## Run the comparison

Use the [recipe and reference data](../benchmarks/sparkles-gb10/README.md) with the serial and resident profiles. For a second check, the engine ships a [streaming test](https://github.com/liuzl/Sparkles/blob/5702916ba297fea6ab7485f3c234d67df0649c00/tests/test_greedy_peer.py) that checks overlap and compares reconstructed SSE output to solo text. A zero difference without observed overlap can be a serial run.

When memory is the constraint, see the [elastic profile](2026-12-20-elastic-memory.md). Its separate measurements include the cost of waking an idle decision model.
