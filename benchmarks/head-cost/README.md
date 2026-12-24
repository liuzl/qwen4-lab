# Timing a file handoff and an MLX decision head

[Study](../../docs/2026-12-24-head-cost.md) · Offline recalculation, Python 3.11+. No network, model weights or GPU required. Run in this directory.

```sh
python3 -OB audit.py
python3 -OB -m unittest test_cost
python3 figures.py
```

The figure generator also needs rsvg-convert and CJK fonts. To run a **new synthetic file microbenchmark** on a Unix machine, use `python3 microbench.py`. This writes and deletes synthetic BF16 buffers in a temporary directory, verifies the bytes, and prints JSON lines. It cannot reproduce engine timings. The CSVs contain selected numerical measurements from the original experiments. No model outputs, prompts, activations or machine paths are needed to recompute the claims.

## What is measured

**transfer.csv** contains 88 measured trials, excluding one warmup per setting. Each row of hidden state is 2,048 BF16 values, or 4,096 bytes. Write one whole buffer or call pwrite once per row. Total time includes creation, checks on file metadata, write, read, unlink and close. No forced flush. The Python test omits Metal synchronization, finite-value checks and model execution.

**requests.csv** contains 144 measured local HTTP requests to an isolated Clef-2 MLX 4-bit adapter built on Splash 841003b4. Both processes used an M3 Max with 64 GiB of memory, a 12 GiB engine budget, single-lane execution, a 128 MiB PLE cache, no ANE and no disk KV cache. The 2 GiB expert cache ran first, then 4 GiB. Each process ran one excluded warmup, 64 synthetic decisions (cases 0–63) and eight extended cases (64–71). Each extension adds 600 repeated words to a short input. Every request used a fresh cache salt and one contiguous file write. The adapter accepted at most 1,024 input tokens including questions.

- elapsed_ms runs from the client request through JSON parsing. submit_to_done_ms includes engine work and the C++ export. export_ms includes finite_ms and pwrite_ms. The total already contains the other intervals.
- File handoff estimate = create_ms + export_ms − finite_ms + read_ms + cleanup_ms. This includes small host-side checks and scheduling costs. The finite check is retained in a hypothetical implementation without a file.
- Head path = wrap_ms + graph_ms + finish_ms. These cover input conversion, the MLX head call, then softmax, materialization into Python values and answer formatting. Lazy evaluation can charge computation to finish_ms. This is wall time through the answer, not a standalone device kernel.
- Combined share = 100 × (handoff + head) / elapsed_ms, computed per request before taking the median. The two component medians need not add up to the median of their sum.
- gpu_span_ms sums Metal command spans. host_wait_ms sums the time inside the host ticket wait calls. A command can already be ready when wait begins. Both measurements can overlap other intervals. Do not add them to the file or head numbers or infer GPU utilization from these spans.

**kernels.csv** and **timing.csv** come from a separate fully resident Qwen4-35B-A3B GGUF service, Splash 1.9.1 at bc9bf6da. The kernel table groups GPU milliseconds by pipeline on a 2,273-token code input. Dispatches were committed separately and serialized for profiling. Shares describe that diagnostic run, not normal wall time.

The timing table holds 68 unprofiled single-lane comparisons after excluding warmups. A selects the original path, B and C walk four and eight row groups, D selects short row groups, N uses 32-column tiles on the eligible 2,048-row Q8_0 projections, S limits that change to the projection with 256 output columns. Each variant is paired with A from its own experiment, input kind and round. The reported percentage is the median of 100 × (1 − candidate time / A time). Inputs were synthetic code or Chinese records, followed by the same counting instruction. The output was capped at 96 tokens. A discarded attempt without confirmed variant selection is excluded.
