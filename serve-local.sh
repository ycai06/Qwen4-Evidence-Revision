#!/usr/bin/env bash
set -euo pipefail
runtime="${QWEN4_STUDY_RUNTIME:-$HOME/.local/opt/llama-b12977}"
weights="${QWEN4_STUDY_WEIGHTS:-$HOME/Documents/Codex/2026-11-26/i-wan-3/outputs/ai-tuning/models/Qwen4-35B-A3B/Qwen4-35B-A3B-UD-Q4_K_XL-00001-of-00002.gguf}"
binary="${QWEN4_STUDY_SERVER:-$runtime/llama-b12977/llama-server}"
cuda_dir="${QWEN4_STUDY_CUDA_LIBRARY:-$runtime/cudart-llama-b12977-bin-ubuntu-cuda-12.8-x64}"
if [[ ! -x "$binary" || ! -r "$weights" ]]; then
    printf '%s
' 'Set QWEN4_STUDY_SERVER and QWEN4_STUDY_WEIGHTS to the compatible server binary and first GGUF shard.' >&2
    exit 2
fi
export LD_LIBRARY_PATH="$cuda_dir${LD_LIBRARY_PATH:+:$LD_LIBRARY_PATH}"
study_root="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
adapters=()
adapter_paths=()
for adapter in pilot-v1 format-control scope-diverse; do
    path="$study_root/runs/$adapter.gguf"
    if [[ -f "$path" ]]; then adapter_paths+=("$path"); fi
done
if (( ${#adapter_paths[@]} )); then
    joined="$(IFS=,; printf '%s' "${adapter_paths[*]}")"
    adapters=(--lora "$joined" --lora-init-without-apply)
fi
exec "$binary" \
    --host 127.0.0.1 --port 18214 --jinja --reasoning-format deepseek \
    --ctx-size 20480 --fit on --fit-target 2304 --n-gpu-layers auto \
    --parallel 1 --threads 8 --threads-batch 12 --alias qwen4 --model "$weights" "${adapters[@]}"
