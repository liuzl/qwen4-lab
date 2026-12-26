# Current-state decisions on Strata · 2026-12-26

## Results

Asking four questions separately improved four-bit exact agreement in all three representations on the RTX 4090 Laptop GPU. Keeping the full event history, separate queries fixed 42 failed joint answers and lost four previously correct cases. The matched-length comment control with separate queries had 95 exact vectors out of 96. Its one failure was an invalid response to the name-existence question. Those four requests together consumed 7.93 seconds at the median, versus 2.08 seconds for the joint request.

| Format | Earlier grant | Process 1 exact /48 | Process 2 exact /48 | Total exact /96 | Invalid vectors | False grants | False denials | Pipe median s |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| Joint | history | 24 | 23 | 47 | 2 | 11/46 | 0/48 | 2.07 |
| Joint | latest | 34 | 34 | 68 | 1 | 4/47 | 0/48 | 2.08 |
| Joint | pad | 32 | 33 | 65 | 0 | 3/48 | 0/48 | 2.08 |
| Separate | history | 42 | 43 | 85 | 0 | 4/48 | 0/48 | 7.97 |
| Separate | latest | 46 | 46 | 92 | 0 | 0/48 | 4/48 | 7.81 |
| Separate | pad | 48 | 47 | 95 | 1 | 0/48 | 0/47 | 7.93 |

The separate history and latest arms each made four permission errors, all in the cedar layout. History allowed revoked access for 0000 and 0001 in both processes. Latest denied valid access for 0010 and 1010 in both processes. The change in error direction matters when choosing a policy. The pad result depends on one filler string, three synthetic layouts and one model build. Keep authorization in a deterministic state check.

### Changing one fact

Each cell below counts pairs where one or more unrelated answers also changed, divided by valid pairs. A pair with changes in multiple unrelated answers counts once. The final column counts four-bit scoring outcomes that differed between processes, treating a malformed output as a distinct invalid outcome.

| Format | Arm | Flip threshold | Flip import | Flip permission | Flip existence | Repeat differences |
|---|---|---:|---:|---:|---:|---:|
| Joint | history | 21/46 | 26/46 | 22/46 | 23/46 | 1/48 |
| Joint | latest | 20/47 | 21/47 | 9/47 | 13/47 | 2/48 |
| Joint | pad | 18/48 | 17/48 | 11/48 | 23/48 | 2/48 |
| Separate | history | 11/48 | 4/48 | 9/48 | 9/48 | 1/48 |
| Separate | latest | 0/48 | 4/48 | 0/48 | 4/48 | 0/48 |
| Separate | pad | 0/47 | 0/47 | 0/47 | 0/47 | 1/48 |

With the original grant present, flipping permission changed unrelated answers in 22/46 joint pairs and 9/48 separate pairs. Separate questions still share the same evidence. Changing one event can affect responses even when the model never sees the other questions. This rules out attributing all changes to earlier generated digits.

## What changed since v1

[The exploratory trial](../context-selection/README.md) tested two answer patterns. It always ran the history arm first for revoked access. Here the four facts vary independently. Each model input already contains the relevant evidence. This isolates how the model uses a short excerpt. Retrieval coverage, long prefill costs and real-world traffic require separate measurements.

[study.py](study.py) generates 16 possible truth vectors in three file layouts. The four bits represent the result of a threshold comparison at equality, an imported Boolean, the final permission and the existence of a name after an update or deletion. For every layout, a given bit changes only its own fact. Each layout also changes identifiers. All cases use the same question wording.

| Arm | Earlier tool assignment | Final assignment |
|---|---|---|
| history | Grant | Grant or revoke |
| latest | Removed | Same as history |
| pad | Neutral comment with the same token count as the earlier grant | Same as history |

The pad control keeps the final event at the original position. The comment changes the text and may itself affect the answer. The permission comparison covers an initial grant followed by a grant or revocation. The query always asks for current state.

Every arm gets a four-digit joint request and four independent one-digit requests. The four individual answers are assembled in the same order for scoring. There are 48 cases × 3 arms × 5 prompts = 720 unique requests per process. The second process replays the exact reverse sequence. Each pair of arms therefore appears in ABBA or BAAB order across processes. Within each question and permission state, each arm occupies each position eight times per process. Each pair that flips only permission has the same within-triplet order. A fixed seed shuffles triplets. This design balances order while allowing residual differences from expert residency and preceding requests.

## Metrics

- Exact counts require all four bits. Each method and arm gets 96 scored vectors from 48 cases in two processes. The two passes are repeated measurements of the same cases.
- Four malformed responses failed exact scoring. Three joint outputs continued beyond four digits. One pad response to a single question contained extra text. Permission and flip denominators exclude invalid vectors. False grants count a 1 on valid revoked vectors and false denials count a 0 on valid granted vectors.
- Pipe time covers GEN to DONE, summing the four individual times for separate queries before taking the median. These requests were interleaved. This estimates serial engine time excluding tokenization, startup and transport.
- For each target bit, flip just that fact within a layout, method, arm and process. Each target yields 24 pairs per process. The unrelated-change count is the number of pairs with any change in the other three answers. A pair can include several changes. The directional check requires both target answers to be correct.
- Repeat changes compare the same case in the two processes. For separate answers, a change in any of the four responses counts. The repeat count includes all sources of runtime variation.
- These are descriptive counts. Pairs share prompts, and the layouts share a generator. This design cannot isolate a specific numerical kernel or explain changes through autoregressive decoding alone.

## Reproduce

Use the [Windows recipe](../../recipes/strata-windows-256k.md), Strata 0.1.84 on the RTX 4090 Laptop, Qwen4-35B-A3B IQ4_XS, INT8 growing KV, IQ4_NL MTP spec 2 and 768 MiB reserve. The runner uses the native pipe with seed 42, 24 generated tokens maximum, thinking disabled, automatic prefill and expert cache, prefix caching disabled and zero arena wait. Set CONFIG to an absolute engine JSON with exe and args including --native. Set TOOLS to the matching terminal/tools directory. Use Python 3.12 from the lab root in a dedicated session.

```powershell
$trial = 'benchmarks/context-selection-v2/study.py'
python -Bu $trial $env:CONFIG $env:TOOLS scripts/windows-replay.py --prepare
if ($LASTEXITCODE) { throw 'Input validation failed' }
python -Bu $trial $env:CONFIG $env:TOOLS scripts/windows-replay.py > requests.jsonl 2> engine.log
if ($LASTEXITCODE) { throw 'Incomplete run' }
```

Both processes reported 5,737 expert slots and zero RAM expert copy under Windows commit pressure. The 1,440 input and generated counts matched the engine log with zero prefix reuse. Regenerating the prompts and decoding every output with the original tokenizer reproduced every digest and answer. Inputs ranged from 146 to 210 tokens.

The preparation check builds and round-trips all 720 prompts with the model tokenizer. Prompt digests cover the complete UTF-8 chat text. The script verifies that decoding the input IDs reproduces that text. Raw DONE records and generated IDs are preserved.

From the repository root, audit the [archived responses](requests.jsonl.gz) with `python3 -SOB benchmarks/context-selection-v2/audit.py`. To audit a new capture, copy [audit.py](audit.py) and [study.py](study.py) to a separate directory with the new gzip-compressed UTF-8 JSONL named requests.jsonl.gz, then run audit.py there.
