# Prefix recovery traces

[Study and figures](../../docs/2026-12-24-prefix-resume.md). The two CSVs contain selected numeric fields from synthetic, single-client runs. No conversation text, salts or host identifiers are required.

Run `python3 -OB audit.py` in this directory with Python 3.11+. It checks the input hashes, schedule, counters and incremental state cost. From the repo root, `python3 scripts/plot-prefix.py` regenerates the English and Chinese diagrams with rsvg-convert and CJK fonts.

- **branches.csv** contains 90 requests. Turns 0, 1 and 2 are the initial prompt and two edits. Cases 1–7 are the seven settings used for the paired median. The arms are original (base), previous page (page), coarse point alone (k1) and coarse plus precise (mix). Case 8 uses a separate off/on switch comparison. The tail column counts added words. Delay is extra sleep between requests. KV match, resumed tokens and junction counts are per-request differences of cumulative counters. State delta is the change in cached state bytes.
- **rotation.csv** contains a separate stress test. Each arm rotates through 24 independent synthetic sessions three times, then replays 12 unchanged. Phases start at zero. Full and control use the standard memory budget with the option on and off. Pressure uses 27 GiB, a 32K context and the option on. State bytes and checkpoint evictions are snapshots. Eviction can remove the extra recovery point.

## Repeat a probe

Use a dedicated, idle, loopback Splash server. The script sends three synthetic requests and samples process-wide counters. Concurrent clients invalidate the comparison. For the original path use [bc9bf6da](https://github.com/liuzl/splash/tree/bc9bf6da0998fe491c19bdcc57ee779c9fef5226). For the combined policy use [dd17ec60](https://github.com/liuzl/splash/commit/dd17ec6067665d3138d0b721c790f9e42599b18a) with SPLASH_TAIL_EDIT_POINT=1 in the engine environment. Use a fresh process for each policy, the same weights and chat template, a single lane, NVFP4 KV, DFlash2 and no thinking. The two exploratory policies are archived for comparison only.

```sh
python3 replay.py --port 18082 --model qwen4-35b-a3b --lines 720
```

Repeat with --delay 3 or --tail 512 to vary one dimension. Each invocation creates a fresh, random cache salt. The probe is an example for an existing installation. It does not provision a model or guarantee the same tokenization, checkpoint layout or latency on other builds.
