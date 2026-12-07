#!/usr/bin/env bash
# Temporary Qwen4-35B-A3B test container on Spark (not a tokenflow node). Flags follow the vLLM day-0 recipe,
# with the same serving envelope as qwen38-vllm-native-lora (131K ctx, 10 seqs, prefix cache, thinking off by default).
set -euo pipefail
docker rm -f qwen4-test 2>/dev/null || true
docker run -d --name qwen4-test --gpus all --ipc=host --network host \
  -v "$HOME/models/RadixArk-Qwen4-35B-A3B-NVFP4:/model:ro" \
  -e VLLM_USE_RUST_FRONTEND=1 -e HF_HUB_OFFLINE=1 \
  vllm/vllm-openai:qwen4 /model \
  --served-model-name qwen4-35b-a3b --host 127.0.0.1 --port 18120 \
  --trust-remote-code --max-model-len 131072 \
  --gpu-memory-utilization 0.30 --kv-cache-memory-bytes 4294967296 \
  --max-num-seqs 10 --max-num-batched-tokens 16384 \
  --enable-prefix-caching --enable-chunked-prefill --disable-flashinfer-autotune \
  --kv-cache-dtype fp8_e4m3 --attention-config.indexer_kv_dtype fp8 \
  --engram-config '{"disk_offload":true}' \
  --enable-auto-tool-choice --tool-call-parser qwen4 --reasoning-parser qwen4 \
  --default-chat-template-kwargs '{"enable_thinking":false}' \
  --speculative-config '{"method":"mtp","num_speculative_tokens":3,"index_share_for_mtp_iteration":true}'
