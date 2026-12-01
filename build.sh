#!/usr/bin/env bash
# Build dist/index.html from Oxford's licensed files. Usage: ./build.sh [path to the Oxford data folder]
# The data folder must hold "Global Cities Index data.xlsx", "City reference.xlsx" and "City reference.gpkg".
set -euo pipefail
ROOT="$(cd "$(dirname "$0")" && pwd)"
DATA="$(cd "${1:-$ROOT/..}" && pwd)"
WORK="$ROOT/build"; mkdir -p "$WORK"; cd "$WORK"
for f in "Global Cities Index data.xlsx" "City reference.xlsx"; do ln -sf "$DATA/$f" "$f"; done
cp "$ROOT"/scripts/*.py .
python3 city_xy.py "$DATA/City reference.gpkg"
python3 gen_v6.py          # conn_data.json: Oxford 2026 scores, raw values, fitted pillar weights
python3 model_params.py    # model_params.json: fitted raw-to-score curves (post-hoc)
python3 progress_data.py   # progress.json: three editions for Jacksonville and the 13 peers
python3 story_data.py      # story_data.json: what the page needs
python3 story_extras.py    # adds under-4M ranks by edition and the cities to watch
python3 assemble.py "$ROOT"
mkdir -p "$ROOT/docs" && cp "$ROOT/dist/index.html" "$ROOT/docs/index.html" && touch "$ROOT/docs/.nojekyll"
python3 "$ROOT/scripts/pace_build.py" "$ROOT"   # yearly milestones page (docs/pace.html)
python3 "$ROOT/scripts/offline.py" "$ROOT"   # embed fonts, add service worker + Home Screen files (iPad offline use)
echo "Done. dist/index.html and docs/index.html (the GitHub Pages copy) are updated."
