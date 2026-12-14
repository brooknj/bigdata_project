#!/usr/bin/env bash
# Full run on Onyxia (VSCode-python or Jupyter-python service), from the repo root
set -euo pipefail
cd "$(dirname "$0")/.."
pip install -q -r src/requirements.txt
bash src/01_ingest.sh
python src/02_pipeline.py
python src/03_verify.py
python src/04_benchmark.py
python src/05_figures.py
