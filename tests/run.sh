#!/bin/bash
# Tests without a window. No network. Uses .venv if it exists, or set PYTHON.
#   bash tests/run.sh --window   also drives the real window
set -euo pipefail
cd "$(dirname "$0")/.."
python=${PYTHON:-python3}
if [[ -z "${PYTHON:-}" && -x .venv/bin/python ]]; then python=.venv/bin/python; fi
"$python" -B test_engine.py
"$python" -B -m unittest test_texts
if [[ "${1:-}" == --window ]]; then "$python" -B smoke.py; fi
