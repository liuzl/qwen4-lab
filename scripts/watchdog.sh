#!/usr/bin/env bash
# Kill the qwen4-test container if Spark's MemAvailable drops below 3 GiB, to protect production vLLM.
while docker inspect -f '{{.State.Running}}' qwen4-test 2>/dev/null | grep -q true || [ "${1:-}" = wait ]; do
  set -- ; a=$(awk '/MemAvailable/{print int($2/1048576)}' /proc/meminfo)
  if [ "$a" -lt 3 ]; then echo "$(date +%T) MemAvailable=${a}GiB -> killing qwen4-test"; docker kill qwen4-test; break; fi
  sleep 2
done
echo "$(date +%T) watchdog exit"
