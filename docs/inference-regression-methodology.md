# How to test a local inference upgrade

[Open the checklist](inference-upgrade-checklist.md) · [Download Markdown](https://raw.githubusercontent.com/liuzl/qwen4-lab/main/docs/inference-upgrade-checklist.md)

Start with a specific failure your user could notice. A booking assistant that crosses a permission threshold, a missing line in a long document and a slow first response require different evidence. Write down the reference behavior and the release decision before collecting timings.

[![Freeze inputs, compare replays and decisions, test cache, overlap, resources and performance, then rehearse rollback. Investigate failures before release and verify recovery afterwards.](../benchmarks/upgrade-figures/workflow.png)](../benchmarks/upgrade-figures/workflow.png)

## 1. Freeze the comparison

Record the source revision, executable and kernel library hashes, hardware, driver, model shards, tokenizer, template, draft model, precision, cache settings and decoding policy. Compare the **rendered token IDs** and option slots. In a multi-question API, record each subrequest length. A total of 8,777 can describe two separate prompts of 4,407 and 4,370 tokens.

Use synthetic cases with stable IDs. Store raw outputs locally. Share the minimum evidence needed for each claim and explain which results a reader can independently recompute.

## 2. Compare four responses per case

Keep option order in the input fingerprint. Reordering a JSON object can change which answer slot a label occupies. Call each build twice with the same case and a fresh salt per pair. Separate these comparisons.

| Check | Evidence | Example of a failure |
|---|---|---|
| Same build, same case | Both full answer objects | Unstable replay |
| Different builds | Action, threshold side and raw scores | Same label, different confidence |
| Against expected behavior | IDs of new errors and resolved errors | Two false permits replaced by two others |
| Token generation | Full ID sequences and first differing index | Identical prefixes through 282 tokens |

An exact compatibility requirement and a quality target can conflict. Preserve original errors in the report, and evaluate quality improvements separately. The [Splash investigation](2026-12-21-numerical-drift.md) shows why. The [Sparkles probe](2026-12-20-greedy-determinism.md) shows how to retain the arrival order that triggered a mismatch.

## 3. Verify the path actually ran

- For cold and hot prompts, record cached-token counts. A repeated prompt can miss. Alternate routes with identical tokens and salt. Confirm that the wrong route cannot inherit state and the right route can still hit.
- For concurrent work, retain admission, start and end events per request. Count intervals that really intersect. Report attempts without overlap separately.
- For a long request, record the accepted input count, generation allowance, observed KV allocation and stream terminator. Require markers near both ends and the middle. Check a short request after the long one.
- For idle memory, record readiness, peak, the release trigger, the released state and the first request after wake. Distinguish manual release from waiting for an idle timer.

## 4. Control the performance question

Run fresh processes A/B/B/A, then reverse the order. Measure startup separately from request latency. For decode, compare the same number of generated tokens and report early stops. For interactive use, also time a natural response from process launch. Keep outliers and per-run values. Two observations per position are a diagnostic, not a reliable estimate of the tail. See the [Windows example](2026-12-21-laptop-256k.md).

## 5. Test the test

Retain a known-bad build or a deliberately broken record. Verify that dropping the final stream event, omitting cache telemetry or moving a score through 0.5 fails the appropriate check. Rehearse a rejected startup on a separate port. Verify the previous binary with an actual request. Check that a deliberate stop stays stopped.

From the repository root, using Python 3.11 or newer:

```sh
python3 -SOB scripts/audit-upgrades.py
python3 -SOB scripts/test_upgrades.py
python3 -SOB scripts/sparkles.py audit
```

The [score recorder](../scripts/decision-regression.py) and [retrieval probe](../scripts/long-context-retrieval.py) test different contracts. Neither authorizes real actions or makes decisions about a production deployment.
