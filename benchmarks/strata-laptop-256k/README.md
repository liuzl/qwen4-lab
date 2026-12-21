# Windows laptop measurements

[Report](../../docs/2026-12-21-laptop-256k.md) · [Recipe](../../recipes/strata-windows-256k.md) · [中文图](kv-zh.png)

Run `python3 -SOB scripts/audit-upgrades.py` from the repository root.

[runs.json](runs.json) contains eight single-process trials. A/B order was oldA, newA, newB, oldB. C/D order was newC, oldC, oldD, newD. The process restarted between trials. Within a trial, read requests in array order. All runs used 262,144 context, MTP spec 2, seed 42, no prompt cache. No OS cache flush. A/B used up to 192 output tokens. C/D used exactly 96. Decode rate is 1,000 × generated / decode_ms. TTFT starts at GEN and ends at the first token on the pipe. ready_s runs from process launch to native READY. elapsed_s runs from sending GEN to reading DONE. Add those two within each process before taking the median for startup plus first answer. Output hashes cover JSON arrays of token IDs. free_vram_mib is a sample after each response.

[retrieval.json](retrieval.json) contains separate loopback HTTP trials, one per length. Times include tokenization, prefill, decode and receiving the stream. The shorter case checked for one marker. The near-limit case required exactly three ordered markers, a stream terminator, input length and explicit zero cache reuse. KV capacity and slot counts are engine log observations. min_commit_mib is the monitoring process's minimum Windows ullAvailPageFile in two-second samples through the long response, distinct from available physical RAM. No raw prompts or machine logs are needed for the offline audit.

The 16 GB figure is GPU memory. The system also used 32 GB host RAM, disk-backed model data and Windows virtual memory.
