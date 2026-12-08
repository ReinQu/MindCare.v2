#!/bin/sh
set -eu

DATA_DIR="${DATA_DIR:-/data}"
CHROMA_PATH="${CHROMA_DIR:-/data/chroma_data}"

mkdir -p "$DATA_DIR" "$CHROMA_PATH"

if [ ! -f "$CHROMA_PATH/chroma.sqlite3" ]; then
  echo "[MindCare] 未检测到知识库向量索引，正在自动执行 python -m app.rag.ingest ..."
  python -m app.rag.ingest
  echo "[MindCare] 知识库索引初始化完成。"
fi

exec uvicorn app.main:app --host 0.0.0.0 --port 8000
