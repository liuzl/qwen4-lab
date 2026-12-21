# Splash paired scoring records

[Investigation](../../docs/2026-12-21-numerical-drift.md) · [Local replay](../../recipes/splash-190.md) · [中文图](paths-zh.png) · [误放行图](permits-zh.png)

Run `python3 -SOB scripts/audit-upgrades.py` from the repository root.

- [comparison.json](comparison.json) lists zero-based case IDs with changes relative to 1.8.2. Union the two lists to count affected cases out of 64. Joint correctness and false permits use cases 0–59 only. Permission examples are in order 9, 33, 62. The action and permit prompts are independent. A permit score of 0.5 or more counts as yes.
- Rows cover the baseline, 1.9.0 candidate, old RoPE alone, sequential GDN alone, both together, then adding the 128-row cutoff and 16-token sparse steps. The last row is the request-scoped implementation with eight-row block lists. Interventions used the new scan kernel and changed a prefill projection policy shared by multiple layers.
- Ordered digests hash the array of parsed answer objects sorted by case ID, serialized with Python JSON sorted keys and compact separators. Two entries represent first calls and replays. Intermediate arms only retained a replay equality flag per case. The published counts and error labels are observations. The underlying evaluation prompts and full model outputs are withheld. The audit checks consistency and recovers the change counts, not independent grading.
- [long.json](long.json) compares a repeated neutral prefix on the boundary case. Each record sums input tokens over two scoring prompts. Both questions are included in the digest.
- [examples.json](examples.json) contains three new English booking simulations. [Off](off.json) and [on](on.json) are actual captures from the fork at fa2d591d. See the replay recipe for the expected nonzero comparison status. These cases illustrate how to run the tool and are separate from the 64-case experiment.
