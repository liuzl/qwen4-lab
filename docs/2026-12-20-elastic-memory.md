# From 80.1 to 36.1 GiB at idle on one DGX Spark

The machine had finished every request. The Qwen4-35B-A3B server still occupied **82,055 MiB**. It also served a second model, Clef-2, and kept two independent generation workers ready. The first question was which allocations could disappear without restarting Qwen4.

We moved a large lookup table to disk, reduced prefix snapshots, and released Clef's private device allocations after 60 idle seconds. Qwen4 kept both generation workers available. The process occupied **36.10 GiB at idle** and **59.72 GiB after a decision woke Clef**. That decision took 3.20 seconds.

[![GPU process memory fell from 80.13 GiB at idle to 36.10 GiB after release and returned to 59.72 GiB after wake.](../benchmarks/sparkles-gb10/figures/memory.svg)](../benchmarks/sparkles-gb10/figures/memory.png)

| Observation | Process GPU memory | What was available |
|---|---:|---|
| Original idle observation | 80.13 GiB | Two generation workers and loaded Clef |
| Revised configuration, after warm checks | 59.71 GiB | Same services, disk-backed table |
| After 60 seconds idle | 36.10 GiB | Generation available, Clef accepts wake requests |
| After one wake | 59.72 GiB | Both models loaded again |

These are individual process readings on GB10 unified memory. The operating system also reported about 66.2 GiB available after release. Adding that figure to the process reading would double-count shared physical resources. The engine's primary allocation counter also omits allocations made by other components.

## What changed

1. **PLE lookup.** Instead of keeping the whole FP8 table on the GPU, each engine reads the rows it needs from one immutable file. They share the row scales. The primary, second generation worker and decision engine have separate readers and staging buffers. A separate same-build comparison saved 18.53 GiB at readiness.
2. **Prefix snapshots.** The primary retains up to 16 GPU snapshots, down from 64. The second worker retains eight. A smaller pool can hurt multi-turn reuse. These short prompts do not measure that penalty.
3. **Decision residency.** The main worker retains the shared read-only weights and vision encoder. A cold request starts one background loader. Admission requires at least 32 GiB of reported available memory. A refused reload returns HTTP 503. The loader allows the OS to retain reclaimable file pages.

The measured **44.03 GiB** idle reduction belongs to the whole configuration. Clef release alone accounted for about 23.61 GiB in the final cycle. A system that serves only Qwen4 cannot claim those savings.

## Six missed deadlines changed the design

The first background loader passed an isolated wake test. With two continuous generators it took 6.29 and 6.65 seconds to restore Clef. Three of twelve decisions timed out in each window. Looking only at generation speed would have rewarded a configuration that dropped a quarter of its decision work.

The 3.20-second request above was a later deployment check. In the earlier isolated trials, the revised workers yielded for 75 ms after each generation step while restoration is in progress. The decision budget stayed at five seconds. The loader took 2.75 and 2.71 seconds, respectively, in the two revised windows. These are recorded loader times. The [audit](../benchmarks/sparkles-gb10/README.md) checks client outcomes separately. Both mixed windows completed all twelve decisions. The longest took 3.33 seconds. Yielding can produce visible gaps in a stream during a wake.

[![The first three decisions missed the deadline in both no-yield windows. All 24 finished within five seconds with yielding.](../benchmarks/sparkles-gb10/figures/deadlines.svg)](../benchmarks/sparkles-gb10/figures/deadlines.png)

| Configuration | First window, tok/s | Second window, tok/s | Decisions within budget and matching |
|---|---:|---:|---:|
| Resident dual worker | 259.88 | 260.93 | 24/24 |
| Elastic, no yield | 246.47 | 249.67 | 18/24 |
| Elastic, bounded yield | 231.66 | 235.21 | 24/24 |

The elastic trial used a six-second idle timer to exercise repeated reloads. The 60-second observation above was a separate deployment check. The two passing profiles differ by **10.36%** in mean mixed generation rate. Several settings and the engine revision changed together. This measures the cost of the bundle. It does not isolate storage latency.

## Does the KV cache survive?

In a [22 December follow-up with recorded counters](../benchmarks/sparkles-gb10/kv-wake/), Qwen4 reused 1,077 of 1,098 input tokens on the next chat turn after Clef woke. Clef releases its own KV pool and processes each decision input from scratch even while resident. Only the decision model went to sleep.

## Choosing a profile

Use resident mode if the next decision has a tight first-request deadline. Consider elastic mode if idle capacity matters more and the application can handle a cold request or retry after admission fails. A cold model can still have warm file pages. Reclaimed pages, slower storage or longer inputs may push a wake past the deadline.

[Hardware, workload, data and replay](../benchmarks/sparkles-gb10/README.md) · [Serving recipe](../recipes/sparkles-gb10.sh) · [Dual-worker design](2026-12-20-shared-weight-concurrency.md)
