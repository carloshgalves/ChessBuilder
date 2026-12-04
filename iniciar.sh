#!/usr/bin/env bash
set -e

cd "$(dirname "$(realpath "$0")")"

source .venv/bin/activate

export CHESSBUILDER_STOCKFISH=/usr/games/stockfish
export CHESSBUILDER_SYZYGY_DIR="$HOME/.local/share/chessbuilder/syzygy"

mkdir -p "$CHESSBUILDER_SYZYGY_DIR"

uvicorn chessbuilder.main:app \
    --host 127.0.0.1 --port 8000 &

BACKEND_PID=$!

trap 'kill "$BACKEND_PID" 2>/dev/null || true' EXIT

cd frontend
npm run dev
