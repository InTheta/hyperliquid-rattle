#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
ulimit -c 0
export PYTHONOPTIMIZE=0
export BOOK="${RATTLE_ROOT:?}/rattle/bazel-bin/hl_replay/hl_replay"
./verify-rattle.sh
python3 cases.py "$BOOK"
python3 model.py "$BOOK"
python3 invariants.py
python3 -m unittest -v test_views test_historical
