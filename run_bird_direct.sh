#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")"

# 模型服务
MODEL_TAG="${MODEL_TAG:-Qwen3-8B}"
API_BASE="${API_BASE:-http://127.0.0.1:8000/v1}"
API_KEY="${API_KEY:-EMPTY}"

# 推理参数
USE_KNOWLEDGE="${USE_KNOWLEDGE:-True}"
TEMPERATURE="${TEMPERATURE:-0.6}"
MAX_TOKENS="${MAX_TOKENS:-16384}"
NUM_THREADS="${NUM_THREADS:-16}"

# 实验标识
RUN_ID="${RUN_ID:-run01}"
RUN_TAG="${RUN_TAG:-}"
# 有命令行参数时，由 Python 根据最终参数生成默认标签和目录。
if [[ -z "$RUN_TAG" && $# -eq 0 ]]; then
  if [[ "${USE_KNOWLEDGE,,}" == true ]]; then
    RUN_TAG="with_evidence_temp${TEMPERATURE%.0}_${RUN_ID}"
  else
    RUN_TAG="no_evidence_temp${TEMPERATURE%.0}_${RUN_ID}"
  fi
fi

# 数据集路径
DATASET="${DATASET:-minidev}"
case "${DATASET,,}" in
  dev)
    mode=dev
    DATASET_DIR="${DATASET_DIR:-../datasets/bird/dev}"
    EVAL_PATH="${EVAL_PATH:-$DATASET_DIR/dev.json}"
    ;;
  mini_dev|minidev)
    mode=mini_dev
    DATASET_DIR="${DATASET_DIR:-../datasets/bird/MINIDEV}"
    EVAL_PATH="${EVAL_PATH:-$DATASET_DIR/mini_dev_sqlite.json}"
    ;;
  *)
    echo "Unsupported DATASET '$DATASET'. Use dev or mini_dev." >&2
    exit 2
    ;;
esac
DB_ROOT_PATH="${DB_ROOT_PATH:-$DATASET_DIR/dev_databases}"

# 输出目录
if (( $# == 0 )); then
  OUTPUT_DIR="${OUTPUT_DIR:-exp_result/direct_bird_${mode/mini_dev/minidev}_${MODEL_TAG//\//_}_${RUN_TAG}}"
fi

output_args=(--run_id "$RUN_ID" --run_tag "$RUN_TAG")
if [[ -n "${OUTPUT_DIR:-}" ]]; then
  output_args+=(--data_output_path "$OUTPUT_DIR")
fi

exec python -u llm/src/gpt_request.py \
  --api_key "$API_KEY" \
  --api_base "$API_BASE" \
  --use_knowledge "$USE_KNOWLEDGE" \
  --mode "$mode" \
  --engine "$MODEL_TAG" \
  --eval_path "$EVAL_PATH" \
  --db_root_path "$DB_ROOT_PATH" \
  "${output_args[@]}" \
  --num_processes "$NUM_THREADS" \
  --temperature "$TEMPERATURE" \
  --max_tokens "$MAX_TOKENS" "$@"
