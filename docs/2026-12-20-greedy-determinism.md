# Temperature zero and a different token at position 283

I swapped the order of two requests, five milliseconds apart. The same Qwen4-35B-A3B prompt produced the same first 282 tokens. Then the answers diverged. Both requests used greedy decoding with seed 42.

This matters for regression tests. If you compare two engines by sending the same traffic to each, a faster engine can change which requests share a decode step. A changed answer may have more than one plausible cause.

## A two-prompt probe

- Companion prompt — `0 0 1 2 3 4 5 6 7 8 9`
- Target prompt — `1 0 Mon Tue Wed Thu Fri Sat Sun`

Each generated 320 tokens with EOS ignored. On one GB10, the diagnostic scheduler waited up to 70 ms for the companion. Both prompts entered prefill together. Direct slot reuse and prefix checkpoints were disabled. We ran each order twice with resident PLE and twice with disk PLE. All four order comparisons gave the following one-based positions.

[![Verifier paths differed at position 218 and emitted counts at 229. The first token mismatch appeared at position 283.](../benchmarks/sparkles-gb10/figures/token-283.svg)](../benchmarks/sparkles-gb10/figures/token-283.png)

| Target position | First observed change |
|---:|---|
| 218 | After the companion finished, slot zero switched to single-user speculation. A nonzero slot kept the batched verifier at width one. |
| 229 | The number of tokens emitted per verification step differed. |
| 283 | The first different token appeared. |

The slot-zero condition is visible in the [original scheduler](https://github.com/liuzl/Sparkles/blob/f1357cd49d986ddf36ebcdc360fdbd32633ce5e4/src/sparkles_scheduler.cpp#L3057-L3064). The slot and earlier batch position also changed. This is evidence about when the paths diverge. It does not identify a single faulty CUDA operation. At temperature zero the sampler chooses the highest score it receives. Changes upstream of the sampler can still affect that choice.

## Three controls that changed the interpretation

**Remove the fast path.** The first token mismatch moved from 283 to 294 on both repeats. The fast path alone could not explain the result.

**Keep decode width at one.** A round-robin prototype matched all 45 pairwise comparisons of ten target runs. Expanding to seven turns per client uncovered three mismatches in fourteen outputs, all on the second client. The 45 comparisons shared samples.

**Separate execution state.** We kept the original slot-zero verifier for each worker and shared the immutable weights. All 36 concurrent requests in the instrumented run matched their solo token sequences. The [performance report](2026-12-20-shared-weight-concurrency.md) covers its cost.

## Try it

Run `python3 scripts/sparkles.py order` against a dedicated listener, then repeat with the other scheduling profiles. The test reverses both 5 ms and 250 ms arrivals. It reports text digests, so it can detect a changed answer without saving it. The [recorded positions](../benchmarks/sparkles-gb10/observations.json) required engine instrumentation and a synchronized prefill. The public HTTP harness does not control that boundary or expose token IDs.

Keep solo versus concurrent comparisons separate from cold versus warm cache comparisons. For a first divergence investigation, record the effective batch width, physical slot, verification path and number emitted on each step. Only then compare token IDs. A passing short test gives evidence for the specific workload and build.

[Full replay instructions](../benchmarks/sparkles-gb10/README.md)
