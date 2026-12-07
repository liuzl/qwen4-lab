#!/usr/bin/env bash
set -euo pipefail
echo "=== $(date) start ==="
curl -fSL -C - --retry 5 "https://huggingface.co/RadixArk/Qwen4-35B-A3B-Dflash2/resolve/main/config.json" -o ~/models/Qwen4-35B-A3B-Dflash2/config.json
curl -fSL -C - --retry 5 "https://huggingface.co/RadixArk/Qwen4-35B-A3B-Dflash2/resolve/main/model.safetensors" -o ~/models/Qwen4-35B-A3B-Dflash2/model.safetensors
echo "=== $(date) dflash2 done ==="
curl -fSL -C - --retry 5 "https://huggingface.co/unsloth/Qwen4-35B-A3B-GGUF/resolve/main/UD-IQ4_XS/Qwen4-35B-A3B-UD-IQ4_XS-00001-of-00002.gguf" -o ~/models/Qwen4-35B-A3B-GGUF/UD-IQ4_XS/Qwen4-35B-A3B-UD-IQ4_XS-00001-of-00002.gguf
echo "=== $(date) shard 1 done ==="
curl -fSL -C - --retry 5 "https://huggingface.co/unsloth/Qwen4-35B-A3B-GGUF/resolve/main/UD-IQ4_XS/Qwen4-35B-A3B-UD-IQ4_XS-00002-of-00002.gguf" -o ~/models/Qwen4-35B-A3B-GGUF/UD-IQ4_XS/Qwen4-35B-A3B-UD-IQ4_XS-00002-of-00002.gguf
echo "=== $(date) all done ==="
