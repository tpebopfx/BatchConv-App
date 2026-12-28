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
if [[ "$1" == release ]]; then
  extra+=(--certificate "${CERT_SHA256:?}" --previous-code "${PREVIOUS_CODE:?}" --release)
fi
mkdir -p verified
python scripts/check_android_apk.py "$apk" --sbom verified/components.cdx.json --version-name "$version" \
  --android-home "$HOME/.buildozer/android/platform/android-sdk" \
  --ndk-home "$HOME/.buildozer/android/platform/android-ndk-r28c" "${extra[@]}"
cp "$apk" verified/
(cd verified && sha256sum ./*.apk >SHA256SUMS)
