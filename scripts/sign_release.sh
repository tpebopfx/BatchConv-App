#!/usr/bin/env bash
# Only this step receives the key. Do not enable xtrace or print tool errors containing aliases.
set +x
set -euo pipefail
umask 077
shopt -s nullglob
for field in RUNNER_TEMP ANDROID_KEYSTORE_BASE64 ANDROID_KEYSTORE_PASSWORD ANDROID_KEY_ALIAS ANDROID_KEY_PASSWORD CERT_SHA256; do
  if [[ -z "${!field:-}" ]]; then echo "Missing $field" >&2; exit 1; fi
done
tools="$HOME/.buildozer/android/platform/android-sdk/build-tools/36.0.0"
cert="${CERT_SHA256//:/}"
[[ $cert =~ ^[[:xdigit:]]{64}$ ]] || { echo "Invalid certificate fingerprint" >&2; exit 1; }
inputs=(bin/*.apk)
[[ ${#inputs[@]} == 1 && ${inputs[0]} == *-unsigned.apk && ${inputs[0]} -nt "$RUNNER_TEMP/build-start" ]]
target="$RUNNER_TEMP/batchconv-signed.apk"
[[ ! -e "$target" && ! -L "$target" ]]
work=$(mktemp -d "$RUNNER_TEMP/signer.XXXXXXXX")
trap 'rm -rf -- "$work"' EXIT
trap 'exit 1' INT TERM HUP
printf '%s' "$ANDROID_KEYSTORE_BASE64" | base64 --decode > "$work/key"
unset ANDROID_KEYSTORE_BASE64
test -s "$work/key"
"$tools/zipalign" -f -P 16 4 "${inputs[0]}" "$work/aligned.apk"
if ! "$tools/apksigner" sign --ks "$work/key" --ks-key-alias "$ANDROID_KEY_ALIAS" \
    --ks-pass env:ANDROID_KEYSTORE_PASSWORD --key-pass env:ANDROID_KEY_PASSWORD \
    --v2-signing-enabled true --v3-signing-enabled true --v4-signing-enabled false \
    --out "$work/candidate.apk" "$work/aligned.apk" >"$work/sign.log" 2>&1; then
  echo "Release signing failed. Check environment credentials and key type." >&2
  exit 1
fi
unset ANDROID_KEYSTORE_PASSWORD ANDROID_KEY_PASSWORD ANDROID_KEY_ALIAS
rm -f "$work/key"
"$tools/apksigner" verify --print-certs "$work/candidate.apk" >"$work/certificates"
actual=$(awk '/^Signer #[0-9]+ certificate SHA-256 digest: / {print $NF}' "$work/certificates")
[[ ${actual,,} == "${cert,,}" ]] || { echo "Unexpected release certificate" >&2; exit 1; }
mv "$work/candidate.apk" "$target"
