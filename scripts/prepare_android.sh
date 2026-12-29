#!/usr/bin/env bash
set -euo pipefail
sudo apt-get update
sudo apt-get install -y ant git zip unzip autoconf automake libtool libtool-bin libltdl-dev \
  pkg-config build-essential zlib1g-dev libffi-dev libssl-dev libsqlite3-dev libbz2-dev \
  libreadline-dev libncurses-dev liblzma-dev libgdbm-dev libgdbm-compat-dev libexpat1-dev \
  gettext autopoint nasm ccache
java -version
# Use Ubuntu's signed package instead of a separate download from archive.apache.org.
export APP_ANDROID_ANT_PATH=/usr/share/ant
test -x "$APP_ANDROID_ANT_PATH/bin/ant"
"$APP_ANDROID_ANT_PATH/bin/ant" -version
echo "APP_ANDROID_ANT_PATH=$APP_ANDROID_ANT_PATH" >> "$GITHUB_ENV"
python -m venv "$RUNNER_TEMP/bc"
source "$RUNNER_TEMP/bc/bin/activate"
python -m pip install 'git+https://github.com/kivy/buildozer@76bac28545c66bbcc671d49aca553a747d69608e' setuptools virtualenv cython 'cmake<4' legacy-cgi
python - <<'PYANT'
import os
from buildozer.specparser import SpecParser

config = SpecParser()
config.read("buildozer.spec")
if config.get("app", "android.ant_path") != os.environ["APP_ANDROID_ANT_PATH"]:
    raise SystemExit("Buildozer did not select the system Ant installation")
PYANT
echo "$VIRTUAL_ENV/bin" >> "$GITHUB_PATH"
echo "VIRTUAL_ENV=$VIRTUAL_ENV" >> "$GITHUB_ENV"
sdk="$HOME/.buildozer/android/platform/android-sdk"
# p4a discovers platforms using avdmanager in cmdline-tools/latest. Buildozer
# still looks for sdkmanager under tools/bin. Expose just that executable there.
tools="$sdk/cmdline-tools/latest"
mkdir -p "$sdk/tools/bin" "$sdk/cmdline-tools"
cp -r "$ANDROID_HOME/licenses" "$sdk/"
cp -RL "$ANDROID_HOME/cmdline-tools/latest" "$tools"
test -x "$tools/bin/avdmanager"
ln -s "$tools/bin/sdkmanager" "$sdk/tools/bin/sdkmanager"
manager="$sdk/tools/bin/sdkmanager"
"$manager" --sdk_root="$sdk" --version
"$manager" --sdk_root="$sdk" 'platform-tools' 'build-tools;36.0.0' 'platforms;android-36'
test -x "$sdk/build-tools/36.0.0/aidl"
test -s "$sdk/platforms/android-36/android.jar"
ANDROID_HOME="$sdk" ANDROID_SDK_ROOT="$sdk" "$tools/bin/avdmanager" list target | tee "$RUNNER_TEMP/targets.txt"
grep -Eq 'API level: 36([[:space:]]|$)' "$RUNNER_TEMP/targets.txt"
