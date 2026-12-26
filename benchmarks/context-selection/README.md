# Context selection on Strata · 2026-12-26

On an RTX 4090 Laptop GPU with 16 GB VRAM, the short dependency-aware prompt kept both permission events and still answered **granted** after revocation at every length. Full context got all six requests right. Keep full context as the reference for these decisions.

## Review · v1 exploratory trial

We regenerated all 54 input token sequences with the original tokenizer and matched their archived digests. The six main examples repeat two answer patterns at three lengths. The four ground-truth bits change together. The selector was adjusted after the 16K pilot and the runner aborts unless C misses and D retains the one-hop definition. These are targeted regression cases. Estimating a natural retrieval failure rate requires independent queries and an unrestricted selector. This trial measures excerpt selection only. It includes no fast-weight training.

All six D requests ran directly after a full request, including retries. KV trimming and profile refill can therefore affect D. Strata started with 5,732 expert slots in the main process and 5,735 in the diagnostic process. The planned RAM expert copies of 3.27 and 3.51 GiB both fell to zero under Windows commit pressure. The file counter deltas describe this configuration. The roughly 31-fold latency ratio at 256K compares paths with different accuracy.

The diagnostic order depended on the final permission. All six revoked pairs ran history first and all six granted pairs ran latest first. This confounds order with the effect of dropping an earlier grant. In both arms, changing only the final permission also changed an unrelated answer in four of six pairs. The diagnostic cannot separate joint-answer interactions, input sensitivity and runtime variability. Independent questions, matched token counts and balanced repeats are needed.

## Main run

30 native requests including six full retries. Each answer must match all four digits. Times include a cold index and retries. The six observations per arm mix three lengths.

| Arm | Raw exact | Full retries | Served exact | Median s | Max s |
|---|---:|---:|---:|---:|---:|
| A Full | 6/6 | 0 | 6/6 | 29.323 | 139.254 |
| B Tail | 0/6 | 0 | 0/6 | 2.620 | 4.634 |
| C Keywords | 0/6 | 6 | 6/6 | 31.447 | 140.879 |
| D Keywords + import | 3/6 | 0 | 3/6 | 2.614 | 4.488 |

Both versions gave the same pattern across lengths. C returned 1011 and 0010. D corrected the imported value in the second version, returning 1011 and 0110. Its three wrong answers passed the import check. C served zero requests directly. Its raw score and retry rate describe a deliberately missing dependency.

| Source tier | A elapsed s (v0 / v1) | D elapsed s | A file MB | D file MB |
|---|---|---|---|---|
| 16K | 7.88 / 7.84 | 2.18 / 2.17 | 21,984 / 21,979 | 9,569 / 9,450 |
| 64K | 29.36 / 29.29 | 2.62 / 2.61 | 86,741 / 86,756 | 9,939 / 9,987 |
| 256K | 138.22 / 139.25 | 4.49 / 4.43 | 413,032 / 413,022 | 12,262 / 12,258 |

The longest full inputs had 261,474 and 261,469 tokens. KV grew to 2.84 GiB, leaving 4,025 of 5,732 expert slots. Both long-tier D requests immediately followed a full prefill, and the engine logged KV trimming and profile refill. Shortening the input also cuts the number of prefill chunks. These measurements cannot isolate the benefit of extra expert slots. Minimum sampled physical and commit headroom were 9,937 and 239 MiB respectively. C took 140.29 and 140.88 seconds including actual fallback at this tier.

## Follow-up on stale permissions

24 more native requests in a fresh process. Keeping only the latest assignment reduced permission errors from 3/12 to 0/12. Exact four-digit answers rose from 5/12 to 6/12. Comparison errors increased from one to three, alias errors stayed at three and existence checks were always correct. The history control also changed one of six original answers on replay despite identical input IDs (16K v1, 0110 to 1110). Treat the one-answer aggregate difference as inconclusive. This small diagnostic supports testing explicit state tracking alongside independent decision checks before adopting a short path. It cannot establish that dropping earlier events preserves overall correctness.

## Reproduce

Use the [Windows 256K recipe](../../recipes/strata-windows-256k.md) with the same Strata 0.1.84, IQ4_XS trunk, IQ4_NL MTP, INT8 growing KV, automatic prefill and expert cache, 768 MiB reserve, spec 2 and Python 3.12. Use the dedicated native config with absolute exe and args paths, including --native. The runner adds --serve and --prompt-cache 0. Each command starts a fresh process and stops it on exit. From the repository root in PowerShell 7, set CONFIG to the JSON path and TOOLS to the matching terminal/tools directory.

```powershell
$trial = 'benchmarks/context-selection/trial.py'
python -Bu $trial $env:CONFIG $env:TOOLS scripts/windows-replay.py > paired.jsonl 2> paired.log
if ($LASTEXITCODE) { throw 'Incomplete main trial' }
python -Bu $trial $env:CONFIG $env:TOOLS scripts/windows-replay.py --diagnose > diagnose.jsonl 2> diagnose.log
if ($LASTEXITCODE) { throw 'Incomplete diagnostic' }
Select-String -Path paired.log -Pattern 'elastic K/V:|K/V grown|K/V trimmed|serve: prompt [0-9]+ tokens|serve: expert tiers:' | ForEach-Object { $_.Line } | Set-Content -Encoding utf8NoBOM counters.txt
```

Keep new captures in a separate folder with a copy of [audit.py](audit.py). Run `python -SOB benchmarks/context-selection/audit.py` to audit the archived [main trial](paired.jsonl), [counter excerpts](counters.txt) and [diagnostic](diagnose.jsonl) offline.

## Design

Each of three synthetic source trees has two versions and seven evidence blocks among generated helpers. Four output digits check a boundary comparison, a value imported under an alias, the latest access setting and whether a name still exists. Version 0 expects 1001 and version 1 expects 0110. All four answers change together. Different lengths use different identifiers but share a template. The 16K pilot informed selection rules. The two larger cases test scaling on this pattern.

- A sends the full tree.
- B keeps the last 1,536 source tokens.
- C ranks whole blocks by inverse document frequency of matching words, then fills with recent blocks. It skips common Python terms such as True and stops at the first block that exceeds the remaining budget.
- D adds the definition for a one-hop Python import before filling the same budget. The question and chat wrapper are separate in all arms.

Order is B C D A then A D C B per size. The main trial deliberately tests missing imports. The runner checks that C omits the definition and D retains it. Both inspect assignments for unresolved imports. A missing definition causes an actual second request with the complete tree after recording the short answer. This measures a retry policy. A preflight check could skip that short generation. B is an unconditional truncation control. The main router only checks imports, so conflicting tool events can pass through.

The diagnostic reruns D with either both assignment events or only the latest assignment to the same key, preserving all other lines. It also flips only the final permission value in each example, for 12 paired comparisons. It alternates which variant runs first. This tests current-state questions under an explicit last-write-wins rule. Questions about history need the original events.

## Measurement

One persistent model per trial. No prefix reuse. Seed 42, thinking disabled, 24-token output limit. The pipe records first token and DONE times. We sum selection, input encoding, GEN-to-DONE and any retry. C and D each get charged the same measured index build once for a cold index. The reused-index estimate subtracts this cost. Fixture generation, validation, process launch, instrumentation and output parsing are excluded. The model, expert tiers and OS cache warm across requests. A nearest-rank p95 over six rows equals the maximum. Per-length samples are individual observations.

File reads are differences of consecutive cumulative expert-tier MB counters. The first B request has no prior counter. This measures logical reads reported by Strata, with prefill and decode combined. KV growth and trimming are engine events. Windows available physical memory and remaining commit allowance are sampled every 250 ms during generation. Neither captures peak GPU allocation. Five generated tokens including the end marker are too few to rank sustained decode rates.
