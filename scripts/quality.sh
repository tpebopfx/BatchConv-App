#!/usr/bin/env bash
set -euo pipefail
mkdir -p reports
python -m pip install --require-hashes -r requirements-dev.lock
python -m pip check
python -c 'import flask, PIL, jsonschema; print(PIL.__version__)'
ffmpeg -version
ffprobe -version
python - <<'PY'
from batchconv.formats import FormatRegistry
assert {'libmp3lame','libopus','libx264','aac','flac','ffv1'} <= FormatRegistry().encoders
PY
python -m compileall -q batchconv main.py colab scripts recipes
ruff check .
python scripts/check_progress.py
while IFS= read -r -d '' script; do
    node --input-type=module --check < "$script"
done < <(find ui -type f -name '*.js' -print0)
bash scripts/test_transfers.sh
python -m scripts.pressure_check
python scripts/generate.py
git diff --exit-code -- colab ui
python -m pytest -q --junitxml=reports/tests.xml
python - <<'PY'
from xml.etree.ElementTree import parse
tests = parse('reports/tests.xml').findall('.//testcase')
if len(tests) < 224 or any(t.find(tag) is not None for t in tests for tag in ("skipped", "error", "failure")):
    raise SystemExit("Expected the full regression suite without skips or failures")
PY
bandit -r batchconv main.py colab -ll -f json -o reports/bandit.json
python -m playwright install --with-deps chromium
python -m scripts.ui_check
python -m scripts.ui_transitions
python -m scripts.ui_addendum
python -m scripts.ui_fps
