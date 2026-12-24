# Auditing expert read-ahead order

[Experiment note](../../docs/2026-12-24-expert-order.md) · Clef-2, MLX 4-bit checkpoint, isolated Splash adapter based on 841003b4, M3 Max with 64 GiB unified memory. Single lane, 12 GiB engine budget, 2 GiB expert budget (936 slots), 128 MiB PLE cache. No ANE or disk KV cache. Experts are streamed from weight files.

This is an **offline recalculation package**. It includes the request-level counters used in the note, without prompts, raw answers, routing traces, model files or the model-specific priority table. It does not run inference. Use Python 3.11+ in this directory.

```sh
python3 -OB audit.py
python3 -OB -m unittest test_order
python3 figures.py
```

The first two commands use only the standard library. The last also needs rsvg-convert and CJK fonts. It redraws both English and Chinese figures. PNG bytes can vary with font versions.

## Three experiments, 308 measurements

- **holdout.csv** contains 24 held-out synthetic requests × three policies, in execution order. Each of three laps visits the same 24 prompts in order. All six policy permutations occur four times. Pair by case across laps. Policy base keeps source ID order. Policy rank uses descending layer-local frequency with stable ties. Policy bands gives priority to experts seen in at least 12 of the 18 calibration requests and keeps ID order inside each band. Count a given expert at most once per layer per calibration request. Freeze the table before testing. The holdout uses different inputs in a similar task family.
- **all-blocks.csv** contains four independent processes in base/rank/rank/base order. Pair blocks 1 and 2, then 4 and 3, by case. Each process ran the same 24 short cases as above and four extended inputs. The first build did not log a separate token count. Blank cells mean unavailable. The 48 short pairs and eight long pairs include repeated prompts.
- **bounded.csv** repeats that design, with the table restricted to eligible prefill blocks of at most 512 rows. Cases 100, 101 and 102 add 12 boundary probes, kept out of the speed comparisons. The threshold applies to rows in an engine step. A long request can span several steps.

The files omit warmups and loader fault tests. The later builds precompute the order before startup. Their absolute latencies cannot be compared directly with the instrumented holdout run. The extended set is small and the cutoff was chosen after seeing the first regression. Each measured case returned the same answer and usage digest across policies in the private verification. The public CSVs support the performance analysis only.

## Counters

The runner took before/after differences of Splash's process-wide prefill counters on an otherwise idle worker. Each row covers one request. See [routing and staging](https://github.com/liuzl/splash/blob/841003b4f566685b4bb699d9ef68cc77c15eb5bb/runtime/model/ExpertStore.cpp) and [counter definitions](https://github.com/liuzl/splash/blob/841003b4f566685b4bb699d9ef68cc77c15eb5bb/runtime/model/ExpertStoreStats.hpp).

| CSV | Definition |
|---|---|
| routed | Sum of distinct expert IDs routed in each layer load |
| missed | Routed experts absent from the resident store |
| read_ahead | Experts whose speculative reads completed in full |
| used_ahead | Nonresident experts supplied by a complete speculative read |
| source_bytes | All bytes requested from weight sources, including prefetch and foreground reads |
| elapsed_ms | Loopback HTTP request through parsing the complete response |

For each request, resident hit share is 1 − missed / routed. Prefetch utilization is used_ahead / read_ahead. Partial reads affect bytes but do not count as fully prefetched experts. Accounting for in-flight reads can straddle requests. OS caching and overlapping work preclude interpreting these as physical disk bytes or exclusive stall time.

The reported reductions use the median of 100 × (1 − candidate / base) over matched pairs. A positive number means less time or fewer bytes. Dividing two separately computed medians answers a different question.
