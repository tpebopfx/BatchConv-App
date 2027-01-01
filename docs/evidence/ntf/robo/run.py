"""Run Gradle/Robolectric in a temporary Android library with the actual service classes."""

import os
import shlex
import shutil
import subprocess
import tempfile
from configparser import ConfigParser
from pathlib import Path
from xml.etree import ElementTree as ET

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]


def manifest():
    config = ConfigParser(interpolation=None)
    config.read(ROOT / "buildozer.spec")
    app = config["app"]
    permissions = [
        f'<uses-permission android:name="android.permission.{name.strip()}" />'
        for name in app["android.permissions"].split(",")
    ]
    service = next(
        arg.split("=", 1)[1]
        for arg in shlex.split(app["p4a.extra_args"])
        if arg.startswith("--extra-manifest-application-xml=")
    )
    # The Android framework Activity substitutes for the SDL launcher in this JVM-only test.
    return f"""<manifest xmlns:android="http://schemas.android.com/apk/res/android">
    {"".join(permissions)}
    <application>
        {service}
        <activity android:name="android.app.Activity" android:exported="true">
            <intent-filter>
                <action android:name="android.intent.action.MAIN"/>
                <category android:name="android.intent.category.LAUNCHER"/>
            </intent-filter>
        </activity>
    </application>
</manifest>"""


def run(folder):
    (folder / "settings.gradle").write_text("rootProject.name = 'notification-check'\n")
    (folder / "gradle.properties").write_text("android.useAndroidX=true\norg.gradle.workers.max=2\n")
    shutil.copy(HERE / "build.gradle", folder)
    package = Path("org/batchconv/bridge")
    main = folder / "src/main"
    java = main / "java" / package
    tests = folder / "src/test/java" / package
    tests.mkdir(parents=True)
    java.mkdir(parents=True)
    for name in ("JobNotice", "JobNotifier", "ProcessingService"):
        shutil.copy(ROOT / "android_src" / package / (name + ".java"), java)
    shutil.copy(HERE / "ProcessingTest.java", tests)
    (main / "res/drawable").mkdir(parents=True)
    shutil.copy(ROOT / "android_res/drawable/bc_status.xml", main / "res/drawable")
    (main / "AndroidManifest.xml").write_text(manifest())
    subprocess.run(
        [os.environ.get("GRADLE", "gradle"), "testDebugUnitTest"], cwd=folder, check=True, timeout=900
    )
    reports = folder / "build/test-results/testDebugUnitTest"
    suite = ET.parse(next(reports.glob("TEST-*.xml"))).getroot()
    cases = [case.attrib["name"] for case in suite.findall("testcase")]
    if len(cases) != 13 or any(int(suite.attrib[k]) for k in ("errors", "failures", "skipped")):
        raise RuntimeError("Incomplete Android service coverage")
    for name in sorted(cases):
        print("PASS", name)


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as work:
        run(Path(work))
