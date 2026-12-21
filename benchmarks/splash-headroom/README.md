# When an engine has 15 GiB left and the host has six

One 64 GiB M3 Max ran Qwen4-35B-A3B UD-Q4_K_M on [Splash 1.8.2](https://github.com/liuzl/splash/blob/841003b4f566685b4bb699d9ef68cc77c15eb5bb/runtime/engine/MemoryGovernor.cpp#L180-L250). A second experiment ran on the same computer. This single observation on 18 December 2026 includes that contention.

Run from the repository root with Python 3.11 or later.

```sh
python3 -SOB benchmarks/splash-headroom/verify.py
```

[The 121 samples](samples.csv) span 120 seconds. Each row contains elapsed seconds, remaining engine budget and host headroom after reserves in bytes, host pressure, active request count and two cumulative counter changes relative to the first sample. Only aggregate counters are included. One request was active at each sample. Its identity and duration cannot be inferred.

| Counter | Observed range or change |
|---|---:|
| Remaining engine budget | 15.30–15.84 GiB |
| Host headroom after reserves | 5.69–6.70 GiB |
| Reservation denials | +120 |
| Failed requests | +0 |

An additional 8 GiB exceeds the host figure and fits within the engine figure at every sample. This is a numerical comparison. We did not attempt that allocation. The actual policy also considers claim priority and reuse. Both limits apply to shared physical memory. A reservation denial can occur without a failed request.
