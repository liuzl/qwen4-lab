# Does the KV cache survive when Clef-2 sleeps?

**Qwen4 reused 1,077 of 1,098 input tokens on the next chat turn.** Its generation worker stayed up while Clef-2, a separate decision model, released and reloaded its private GPU allocations. The client still sent the chat history. The server only had to prefill 21 tokens.

## A question across a quiet minute

On 22 December 2026 we ran one greedy client on a DGX Spark with [Sparkles 4c3031e](https://github.com/liuzl/Sparkles/commit/4c3031e90d49a428c7f513ab43e333e9befb5bc9), Qwen4-35B-A3B and Clef-2. We used the [GB10 setup](../README.md) with a 60-second Clef idle timer. Both runs stayed on the primary generation worker in the same server process.

The first message assigned indigo to A and amber to B, followed by 128 lines of weekday names and a question about A. Qwen4 answered indigo. We sent a separate 303-token decision to Clef, waited for its state to change from resident to released, then repeated that decision to wake it. No generation request intervened.

We sent the original message, Qwen4’s reply and a new question about B to `/v1/chat/completions`. Qwen4 answered amber. Both requests used temperature zero, seed 42, thinking disabled and a 12-token output limit.

| Turn | Input | Cached | Prefilled |
|---|---:|---:|---:|
| Ask for A | 1,075 | 13 | 1,062 |
| Ask for B after wake | 1,098 | 1,077 | 21 |

The answer alone cannot prove reuse. The response reported 1,077 cached tokens. The scheduler recorded one [live slot hit](https://github.com/liuzl/Sparkles/blob/4c3031e90d49a428c7f513ab43e333e9befb5bc9/src/sparkles_scheduler.cpp#L2082-L2110), 1,077 more cached tokens, 21 more prefill tokens and zero additional disk KV hits. A live slot can include tokens from the previous answer.

## A separate control with identical input

We also repeated a raw completion with a one-token output limit. This checks cache behavior, not answer quality.

| Clef state | Input | Cached | Prefilled |
|---|---:|---:|---:|
| Resident, initial request | 1,036 | 0 | 1,036 |
| Resident, repeat | 1,036 | 976 | 60 |
| Released, repeat | 1,036 | 976 | 60 |
| Restored, repeat | 1,036 | 976 | 60 |
| Restored, extended input | 1,041 | 1,036 | 5 |

Why 60? On this [stable greedy path](https://github.com/liuzl/Sparkles/blob/4c3031e90d49a428c7f513ab43e333e9befb5bc9/src/sparkles_scheduler.cpp#L2387-L2405), the engine leaves at least 48 tokens and aligns the checkpoint down to a 16-token page. That puts it at 976 even before Clef goes to sleep.

## What Clef has to redo

The [idle release](https://github.com/liuzl/Sparkles/blob/4c3031e90d49a428c7f513ab43e333e9befb5bc9/src/clef_lane.h#L65-L81) targets [Clef’s own engine and private KV pool](https://github.com/liuzl/Sparkles/blob/4c3031e90d49a428c7f513ab43e333e9befb5bc9/src/models/qwen4/clef.cu#L267-L337). Its KV does not survive. Even while resident, Clef [resets at the start of each new long request or short batch](https://github.com/liuzl/Sparkles/blob/4c3031e90d49a428c7f513ab43e333e9befb5bc9/src/models/qwen4/clef.cu#L548-L611). If a caller submits the full history for every decision, Clef processes it every time. Waking also incurs reload time.

These are two examples of reuse on one worker. Eviction, routing to a different worker, changed prefixes or a server restart can change the result. Three earlier attempts stopped at guard checks, two for extra generation traffic and one for a busy service. We excluded all three from the tables. This sample cannot estimate a hit rate.

## Check the recorded counters

Run from the repository root with Python 3.11 or later. No model or network access is required.

```sh
python3 -SOB benchmarks/sparkles-gb10/kv-wake/verify.py
```

Each [CSV row](windows.csv) is a snapshot. Time is relative to probe start and includes intentional waits. The last seven columns are cumulative changes since the first snapshot in each run. The prompt, cached and correctness fields describe the generation request **between the preceding row and this one**. A blank means the field does not apply. The [script](verify.py) checks the sequence, residency transitions, recorded answers’ pass flags and counter deltas. It cannot reconstruct the original GPU state.

[Original memory and deadline experiment](../../../docs/2026-12-20-elastic-memory.md)
