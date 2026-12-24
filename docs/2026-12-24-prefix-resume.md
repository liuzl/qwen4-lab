# A KV match can extend past the last recoverable state

On a 64 GiB M3 Max running Qwen4-35B-A3B UD-Q4_K_M with Splash 1.9.1, a 9,300-token request matched 9,248 tokens in the KV cache. The engine resumed at 4,096. It had to replay 5,152 matched tokens before reaching the 52-token suffix. [Data, audit and probe](../benchmarks/prefix-resume/)

[![The original build replays 5,152 matched tokens. The candidate replays 32.](../benchmarks/prefix-resume/resume.svg)](../benchmarks/prefix-resume/resume.png)

A synthetic block of code stayed fixed. Only the task number at the end changed. A cold prompt took 7.156 seconds to first visible text. The first edit took 3.987 seconds. The next edit took 104 milliseconds. Both edits matched the same number of KV tokens.

[![Cold prompt and the next two edits take 7.156, 3.987 and 0.104 seconds.](../benchmarks/prefix-resume/edits.svg)](../benchmarks/prefix-resume/edits.png)

## What the first edit saves for the next one

The [cache lookup](https://github.com/liuzl/splash/blob/bc9bf6da0998fe491c19bdcc57ee779c9fef5226/runtime/engine/Cache.cpp#L390-L419) searches the matched pages for a restorable composite state. The [planner](https://github.com/liuzl/splash/blob/bc9bf6da0998fe491c19bdcc57ee779c9fef5226/runtime/engine/Engine.hpp#L108-L128) spaces progress points 4,096 tokens apart and leaves a 2,048-token margin at both ends. The prompt replay state was past the edit. The first edit rebuilt the state at the branch. The next request could use it. Waiting three seconds before editing still yielded a 4,096-token resume point.

Our [opt-in change](https://github.com/liuzl/splash/commit/dd17ec6067665d3138d0b721c790f9e42599b18a) adds a disposable state at the last multiple of 1,024 strictly before the prompt replay point when eligible. When the next request resumes there and matches farther, it saves the precise branch point even for a short gap. This keeps the earlier progress checkpoint available. The first edit in this case resumed at 9,216 and took 130 ms.

## The price of a faster edit

Across seven synthetic settings, the median of the paired first-edit time reductions was 84.34%. Compute 100 × (1 − candidate / baseline) within each setting, then take the median. The initial request was 1.97% slower by the same measure. The second edit was 0.69% faster. Each setting ran once per arm in a fixed order. These are descriptive observations. The seven cases share templates and do not estimate traffic percentiles.

Each extra state cost 19.75 MiB on this model. In a separate rotation, 24 initial requests added 474 MiB relative to control. After the first edit the groups occupied the same space. Under the smaller memory budget, only 9 of 24 first edits used the extra point. An edit farther back in a 6,841-token prompt resumed at 4,096 in both builds. The mechanism helps only if the branch is beyond the new state and the state survives.
