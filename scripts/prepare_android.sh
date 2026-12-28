#!/usr/bin/env bash
set -euo pipefail
sudo apt-get update
sudo apt-get install -y git zip unzip autoconf automake libtool libtool-bin libltdl-dev \
  pkg-config build-essential zlib1g-dev libffi-dev libssl-dev libsqlite3-dev libbz2-dev \
  libreadline-dev libncurses-dev liblzma-dev libgdbm-dev libgdbm-compat-dev libexpat1-dev \
  gettext autopoint nasm ccache
java -version
python -m venv "$RUNNER_TEMP/bc"
source "$RUNNER_TEMP/bc/bin/activate"
python -m pip install 'git+https://github.com/kivy/buildozer@76bac28545c66bbcc671d49aca553a747d69608e' setuptools virtualenv cython 'cmake<4' legacy-cgi
echo "$VIRTUAL_ENV/bin" >> "$GITHUB_PATH"
echo "VIRTUAL_ENV=$VIRTUAL_ENV" >> "$GITHUB_ENV"
sdk="$HOME/.buildozer/android/platform/android-sdk"
manager="$ANDROID_HOME/cmdline-tools/latest/bin/sdkmanager"
mkdir -p "$sdk"
test -x "$manager"
cp -r "$ANDROID_HOME/licenses" "$sdk/"
ln -s "$ANDROID_HOME/cmdline-tools/latest" "$sdk/tools"
"$manager" --sdk_root="$sdk" 'platform-tools' 'build-tools;36.0.0' 'platforms;android-36'
test -x "$sdk/build-tools/36.0.0/aidl"
test -s "$sdk/platforms/android-36/android.jar"
