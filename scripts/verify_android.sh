#!/usr/bin/env bash
set -euo pipefail
shopt -s nullglob
apks=(bin/*.apk)
if (( ${#apks[@]} != 1 )); then echo "Expected one fresh APK" >&2; exit 1; fi
apk="${apks[0]}"
test "$apk" -nt "$RUNNER_TEMP/build-start"
test "$(git -C .buildozer/android/platform/python-for-android rev-parse HEAD)" = "$(awk -F ' = ' '$1=="p4a.commit"{print $2}' buildozer.spec)"
version="$(awk -F ' = ' '$1=="version"{print $2;exit}' buildozer.spec)"
extra=()
case "$1" in
  release|unsigned-release)
    [[ "$apk" == *-unsigned.apk ]]
    extra+=(--certificate "${CERT_SHA256:?}" --previous-code "${PREVIOUS_CODE:?}" "--$1")
    if [[ $1 == release ]]; then
      apk="$RUNNER_TEMP/batchconv-signed.apk"
      [[ -s "$apk" && "$apk" -nt "$RUNNER_TEMP/build-start" ]]
    fi
    ;;
  debug) ;;
  *) echo "Unknown verification mode" >&2; exit 1 ;;
esac
mkdir -p verified
old=(verified/*.apk)
(( ${#old[@]} == 0 )) || { echo "Stale APK in verified/" >&2; exit 1; }
python scripts/check_android_apk.py "$apk" --sbom verified/components.cdx.json --version-name "$version" \
  --android-home "$HOME/.buildozer/android/platform/android-sdk" \
  --ndk-home "$HOME/.buildozer/android/platform/android-ndk-r28c" "${extra[@]}"
if [[ $1 == unsigned-release ]]; then
  cp verified/components.cdx.json "$RUNNER_TEMP/unsigned.cdx.json"
  exit 0
fi
if [[ $1 == release ]]; then
  python - "$RUNNER_TEMP/unsigned.cdx.json" verified/components.cdx.json <<'PY'
import json
import sys
from pathlib import Path
before, after = [json.loads(Path(p).read_text())["components"] for p in sys.argv[1:]]
if before != after:
    raise SystemExit("Packaged components changed during signing")
PY
  cp "$apk" "verified/batchconv-$version-arm64-v8a-release.apk"
else
  cp "$apk" verified/
fi
(cd verified && sha256sum ./*.apk >SHA256SUMS)
