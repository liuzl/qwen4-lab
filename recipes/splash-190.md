# Compare System One scores on Apple9

Use [the matching fork at fa2d591d](https://github.com/liuzl/splash/tree/fa2d591d269ee011449b9c3bd4b4f19b5c2fa70f) on a supported Mac with Xcode and Metal tools. The optional path requires Qwen4-35B, NVFP4 KV and no YaRN. Our M3 Max had 64 GB. Keep the frontend and native binary at the same revision. Use a local model directory containing both UD-Q4_K_M shards, a compatible DFlash2 draft and the projector. In the Splash checkout, define MODEL_DIR, DRAFT_DIR and MMPROJ as absolute paths.

```sh
SPLASH_SYSTEMONE_COMPAT=0 ./splash serve \
  --model unsloth/Qwen4-35B-A3B-GGUF:UD-Q4_K_M \
  --served-model-name qwen4-35b-a3b --model-dir "$MODEL_DIR" \
  --draft-model "$DRAFT_DIR" --mmproj "$MMPROJ" --offline \
  --host 127.0.0.1 --port 18082 --max-context 1048576 \
  --kv-format nvfp4 --ple-memory 2G --disable-ane --max-concurrent-requests 1
```

In qwen4-lab run the first command below. Stop that test instance and restart it with SPLASH_SYSTEMONE_COMPAT=1. Run the second command and compare. Use an empty output directory. The recorder refuses to overwrite files.

```sh
python3 -SOB scripts/decision-regression.py record --port 18082 off.json
python3 -SOB scripts/decision-regression.py record --port 18082 on.json
python3 -SOB scripts/decision-regression.py compare off.json on.json
```

Capture format v2 preserves the order of cases, questions and nested choice labels in the input digest. Output hashes still sort object keys. Re-record v1 captures before comparing because their digest lost slot order. For the bundled captures, we recomputed only the input metadata from the original examples file and retained both recorded answers.

Each case receives its own random salt. The second call reuses that salt. Both scoring calls start from zero. The tool checks the same input set and model alias, reports replay mismatches separately, and exits 1 on any observed difference. It compares parsed answers, excluding usage. It cannot inspect server configuration or prove that rendering was identical. Pin weights, templates, server settings and code independently.

For a dry comparison use the two captures in [benchmarks/splash-numerical-drift](../benchmarks/splash-numerical-drift/README.md). We observed full differences for all three examples, no action or threshold differences, and no replay failures. The public example set is deliberately small. To add cases, pass a JSON object like examples.json via --cases. Keep action as a choice and permit as a noul question.
