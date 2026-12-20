#!/usr/bin/env bash
# Run from the root of the pinned Sparkles checkout. Bind to loopback only.
set -euo pipefail
mode=${1:?choose dynamic, serial, resident or elastic}
export SPARKLES_STABLE_GREEDY=1 SPARKLES_GREEDY_PEER=0
export SPARKLES_CLEF_IDLE=0
unset SPARKLES_CLEF SPARKLES_CLEF_RELEASE_SECONDS SPARKLES_CLEF_ASYNC_RESTORE \
  SPARKLES_CLEF_RETAIN_FILE SPARKLES_CLEF_MIN_AVAILABLE_GIB SPARKLES_CLEF_RESTORE_YIELD_MS
table=models/qwen4_ple_fp8.bin
slots=64
storage=--no-ple-disk
case "$mode" in
  dynamic) export SPARKLES_STABLE_GREEDY=0; slots=0 ;;
  serial) ;;
  resident) export SPARKLES_GREEDY_PEER=1 ;;
  elastic)
    : "${SPARKLES_CLEF_DIR:?elastic requires a prepared Clef-2 directory}"
    storage=--ple-disk
    slots=16
    export SPARKLES_GREEDY_PEER=1 SPARKLES_CLEF_RELEASE_SECONDS="${IDLE_SECONDS:-60}"
    export SPARKLES_CLEF_ASYNC_RESTORE=1 SPARKLES_CLEF_RETAIN_FILE=1
    export SPARKLES_CLEF_RESTORE_YIELD_MS=75 SPARKLES_CLEF_MIN_AVAILABLE_GIB=32 ;;
  *) echo "Unknown mode" >&2; exit 2 ;;
esac
if [[ -n ${SPARKLES_CLEF_DIR:-} ]]; then
  export SPARKLES_CLEF_DIR
  cmp "$table" "$SPARKLES_CLEF_DIR/clef.ple"
  table="$SPARKLES_CLEF_DIR/clef.ple"
  export SPARKLES_CLEF=shared
fi
set --
if [[ -n ${KV_DIR:-} ]]; then
  mkdir "$KV_DIR"
  set -- --kv-disk-dir "$KV_DIR" --kv-disk-max-gb 64
fi
exec ./build/sparkles_server --arch qwen4 --host 127.0.0.1 --port "${PORT:-8000}" \
  --model-name qwen4-35b-a3b --model models/qwen4_recipe_b_plus_h2.q4gb10 \
  --tokenizer-dir models/Qwen4-35B-A3B --dflash2 models/Qwen4-35B-A3B-Dflash2 \
  --max-ctx 1048576 --max-batch 32 --kv-pages 89600 --prefix-cache-slots "$slots" \
  --ple-fp8-file "$table" "$storage" "$@"
