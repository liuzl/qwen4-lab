# Replaying the GB10 serving experiments

Start with Python 3.11+ in the root of this checkout. The audit reads only local JSON. It needs no GPU, network, weights or other repository.

```sh
python3 -SOB scripts/sparkles.py audit
```

The audit recomputes throughput from elapsed times, checks all 112 mixed generation digests against [14 solo references](solo.json), counts successful decisions including the failed control, and checks the recorded order breakpoints. [runs.json](runs.json) contains two trials per configuration. Each trial has 14 × 320 output tokens and 12 scheduled decisions. Use the mean of the two **unrounded** rates. The generation clock starts before submitting the clients and stops when the polling loop observes both finished. It includes prompt processing, queueing, HTTP and up to roughly one polling interval (30 ms plus probe cost). Decisions have a separate deadline and remain in the denominator.

[observations.json](observations.json) contains selected measurements. The order records compare the target arriving first with it arriving second. R and D mean resident and disk PLE. Each pair in `at` gives the path code and width at the first token mismatch. Code 2 means slot-zero speculation and 3 means batched block verification. These counters came from a diagnostic build. The raw token IDs were transient. The audit checks the reported positions and cannot reconstruct them. Instrumented first-token times start at scheduler enqueue. Memory fields are MiB attributed to the process by NVIDIA, except for wake time in ms.

## Optional live run

Use a dedicated idle DGX Spark with CUDA 13.5 and enough free unified memory for **startup**, even for the elastic recipe. Build in a clean directory per revision. Use the [public Sparkles fork](https://github.com/liuzl/Sparkles) and [model preparation instructions](https://github.com/liuzl/Sparkles/blob/d0f3fe6078c17a7e851a488f7dc71796c3771ffc/README.md). The measured setup used Qwen4-35B-A3B Q4GB10 recipe B plus H2, DFlash2 NVFP4 with tree and suffix speculation, NVFP4 KV, a 1,048,576-token limit, 89,600 KV pages, a 32-slot primary and an enabled vision sidecar. The synthetic workload is text only. Use matched weights, tokenizer and drafter. Record local file hashes before comparing results. This release does not pin every model file by digest.

```sh
export LAB="$PWD"
git clone --branch deploy/spark https://github.com/liuzl/Sparkles.git
cd Sparkles
git switch --detach d0f3fe6078c17a7e851a488f7dc71796c3771ffc
make -j2 build/sparkles_server
# Prepare models/ as documented above. Leave SPARKLES_CLEF_DIR unset for generation only.
bash "$LAB/recipes/sparkles-gb10.sh" resident
```

In another terminal, from qwen4-lab, run the order test. It sends nine target requests in total and eight companion requests. Any target mismatch exits nonzero. An HTTP test cannot force the two prompts into the same prefill wave. Use `dynamic` for a sensitivity check and `serial` or `resident` for controls. The original synchronized trace used a separate diagnostic scheduler.

```sh
python3 scripts/sparkles.py order
```

For mixed and wake tests, the operator must supply a **preconverted** Clef-2 Q4GB10 backbone, FP8 PLE and supporting files listed in the [engine guide](https://github.com/liuzl/Sparkles/blob/d0f3fe6078c17a7e851a488f7dc71796c3771ffc/docs/CLEF2.md). Acquisition and conversion of these artifacts are outside this package. The launcher compares both PLE files before sharing. Keep files immutable. For the historical resident comparison, build the same way at `5702916ba297fea6ab7485f3c234d67df0649c00` and run `resident` and `serial` separately. For elastic use `d0f3fe6`. Use a fresh KV directory each time. Stop the previous process before switching modes.

```sh
# From the Sparkles checkout
export SPARKLES_CLEF_DIR=/path/to/prepared-clef
export KV_DIR="$(mktemp -d)/kv"
IDLE_SECONDS=6 bash "$LAB/recipes/sparkles-gb10.sh" elastic
```

From qwen4-lab, supply the local server PID for the memory probe. The wake test waits for a release and sends one synthetic request. The mixed test runs two windows of approximately 20 seconds each. To start the first with Clef released, wait for `clef_residency=released` on `/health`. The original runs included prior warmup and paired requests, so this shorter replay may start with a different cache history.

```sh
python3 scripts/sparkles.py wake --pid "$SERVER_PID"
python3 scripts/sparkles.py mixed
```

[decisions.json](decisions.json) contains the 12 synthetic Chinese states, ordered criteria, token counts and reference hashes. Digests use SHA-256 of Python's `json.dumps(value, sort_keys=True).encode()` on the returned text string or the complete answers object. An exact match measures repeatability against a prior run. No request triggers a purchase or any other external action. Differences in a local build should be investigated before drawing performance conclusions.

## Render the figures

Run `python3 scripts/plot_sparkles.py` from the repository root with
`rsvg-convert` on PATH. It reads the saved observations and trial records.
Use Helvetica Neue, Menlo and Hiragino Sans GB or metric-compatible fonts
with Chinese coverage. Font substitution can change text width.
The [mobile timeline](figures/token-283-mobile.png) and
[stacked latency chart](figures/deadlines-mobile.png) use the same data as
the wide versions. The paired bars show consecutive runs in submission order.
