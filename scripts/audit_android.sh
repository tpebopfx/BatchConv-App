#!/usr/bin/env bash
set -euo pipefail
python -m venv "$RUNNER_TEMP/installed-audit"
source "$RUNNER_TEMP/installed-audit/bin/activate"
python -m pip install --require-hashes -r requirements-dev.lock
python -m scripts.audit_android
