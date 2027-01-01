#!/usr/bin/env bash
set -euo pipefail
classes="$(mktemp -d)"
trap 'rm -rf "$classes"' EXIT
javac --release 8 -encoding UTF-8 -d "$classes" \
  android_src/org/batchconv/bridge/DocumentTransfers.java tests/java/DocumentTransfersTest.java \
  android_src/org/batchconv/bridge/JobNotice.java tests/java/JobNoticeTest.java \
  android_src/org/batchconv/bridge/ProjectLink.java tests/java/ProjectLinkTest.java
java -ea -cp "$classes" org.batchconv.bridge.DocumentTransfersTest
java -ea -cp "$classes" org.batchconv.bridge.ProjectLinkTest
java -ea -cp "$classes" org.batchconv.bridge.JobNoticeTest
