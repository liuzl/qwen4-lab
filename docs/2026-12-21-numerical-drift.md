# Same weights, different decisions

*Qwen4-35B-A3B · M3 Max, 64 GB · [Measurements](../benchmarks/splash-numerical-drift/README.md) · [Replay recipe](../recipes/splash-190.md)*

A simulated booking rule said “strictly below 500.” The fare was exactly 500. Both builds chose **stop**. A second question asked whether the purchase was authorized. Its score went from **0.000614 to 0.740064**. A caller using a cutoff of 0.5 would have flipped that decision.

The regression was easy to miss. On the first 60 cases, both builds got 49 actions and 52 permission labels right. Both produced two false permits. The [case matrix](../benchmarks/splash-numerical-drift/cases.csv) shows the old pair of errors disappearing and two new ones taking their place.

[![False permits moved from cases 55 and 56 to cases 9 and 33. The scoped fix restored the original two.](../benchmarks/splash-numerical-drift/permits.svg)](../benchmarks/splash-numerical-drift/permits.png)

## Replaying a build and replacing it answer different questions

We compared two commits of [our Splash fork](https://github.com/liuzl/splash), [1.8.2](https://github.com/liuzl/splash/tree/841003b4f566685b4bb699d9ef68cc77c15eb5bb) and a [1.9.0 candidate](https://github.com/liuzl/splash/tree/042201ec0f4ef3bcf84004b34341e1701e071246). These results apply to those commits and this hardware. Both used the same UD-Q4_K_M shards, DFlash2, NVFP4 KV, 2 GiB PLE cache, ANE off, and a 1M configured ceiling.

We sent 64 synthetic scenarios at concurrency one. Each had two separate scoring prompts. The first 60 had a fixed evaluation protocol. Four follow-ups extended the comparison. We assigned a fresh cache salt per case and replayed it immediately. All 256 scoring subrequests per build had zero prefix reuse. The 128 distinct rendered inputs, token sequences and answer slots matched across builds. The prompts were 142–229 tokens long.

Each build reproduced all 64 full answer objects on replay. Across builds, **all 64 changed numerically**. Seven actions changed and seven other cases crossed the permission cutoff. Joint correctness on the main 60 fell from 46 to 44. We used simulated permissions only. Real authorization belongs in application policy.

## Find the first difference before changing a threshold

We compared buffer digests in separate instrumented builds, then checked the final scores without the tracing hooks. Three permission prompts had 166, 152 and 177 rows. Their normalized inputs matched at layer 0. The first observed difference appeared at the hyper-connection down projection.

On Apple9 the upper limit for a staged projection had moved from 128 to 192 rows. All three prompts fell inside that interval. Restoring 128 realigned those checkpoints. The same booking case's **action** prompt had 203 rows. Its first difference was at the gated delta network (GDN) branch output. One scenario exercised two kernel paths.

[![Moving the cutoff from 128 to 192 changes the path for 166 rows but leaves 203 on Prefill.](../benchmarks/upgrade-figures/projection.svg)](../benchmarks/upgrade-figures/projection.png)

[![The candidate differed on 14 cases. Old RoPE alone gave 15, sequential GDN alone 11, both 10, then 7 with the projection cutoff and zero with the shorter attention step.](../benchmarks/splash-numerical-drift/paths.svg)](../benchmarks/splash-numerical-drift/paths.png)

The highest joint score among these interventions was 47/60 with old RoPE rounding and sequential GDN. For a network timeout with no receipt, that build still chose verify, but its separate permission score rose to 0.5321 and crossed the retry cutoff. We kept the cutoff fixed. The goal was to explain why the decisions moved.

[![Eight configurations across 64 cases. Under old RoPE alone both outputs change for case 63. Red marks new false permits relative to the baseline.](../benchmarks/upgrade-figures/matrix.svg)](../benchmarks/upgrade-figures/matrix.png)

With those two changes and the projection cutoff, the next discrepancy appeared in layer 3. Every active query head, both KV heads' packed codes and their scales had matching 64-bit digests on the three probes. Attention outputs differed. Disabling the single-split reduction shortcut left the answers unchanged. Restoring 16-token steps in sparse attention instead of 32 restored all three. The step width changes how online softmax groups its terms. This experiment cannot assign the effect to one floating-point instruction.

## A longer input broke the apparent fix

All 64 short answer objects now matched the older build. Joint correctness was back to 46/60. We prepended repeated neutral text to the booking scenario. At 4,407 action tokens and 4,370 permission tokens the permission score moved from 0.00000615 to 0.000169. Both still said no. A test checking only the side of the threshold would have passed.

The old path formed one ordered union of selected blocks for eight query rows. The new implementation formed separate lists for each group of four. We restored an eight-row list with twice the capacity, reusing the same scratch space. Both longer probes and their immediate replays then matched the old answer objects. The [long-input records](../benchmarks/splash-numerical-drift/long.json) report **combined** token counts for both questions.

## Keep compatibility local to the caller

[The resulting change](https://github.com/liuzl/splash/commit/fa2d591d269ee011449b9c3bd4b4f19b5c2fa70f) opts only System One scoring into the old arithmetic. Each question prefills alone, with a distinct cache namespace. Generation and judgments keep the normal plans. With identical 203-token input and salt, we alternated scoring and generation. The first generation reported zero cached tokens. The second reported 192. Four generation/score pairs and two score/score pairs overlapped in a separate two-lane check and retained the reference decisions.

The original errors also came back. The scoped path preserves behavior for a particular application. We have no evidence that the older RoPE rounding is closer to the model reference. Ordinary generated code still varied with automatic verification width.

[Run the comparison](../recipes/splash-190.md) · [Build an upgrade test](inference-regression-methodology.md)
