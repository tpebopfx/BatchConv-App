"""Audit the PyPI distributions actually present in the inspected Android SBOM."""

import json
import re
import subprocess
import sys
import tempfile
from pathlib import Path

from scripts.check_audit import clean


def package_lock(bom):
    records = []
    for item in bom["components"]:
        if item["type"] != "library":
            continue
        name, version = item["name"], item["version"]
        # The Android bridge is bundled by p4a. It is unrelated to PyPI's android package.
        if (name, version) == ("android", "1.0"):
            continue
        if not re.fullmatch(r"[a-z0-9][a-z0-9-]*", name) or not re.fullmatch(r"[\w.]+", version):
            raise ValueError("Invalid distribution metadata")
        records.append(f"{name}=={version}")
    if not records or len(records) != len(set(records)):
        raise ValueError("Missing or repeated distributions")
    return "\n".join(sorted(records)) + "\n"


def main():
    directory = Path("verified")
    lock = package_lock(json.loads((directory / "components.cdx.json").read_text()))
    report = directory / "android-audit.json"
    report.unlink(missing_ok=True)
    with tempfile.TemporaryDirectory() as tmp:
        requirements = Path(tmp) / "android.txt"
        requirements.write_text(lock)
        result = subprocess.run(
            [
                sys.executable,
                "-m",
                "pip_audit",
                "--disable-pip",
                "--no-deps",
                "-r",
                str(requirements),
                "-f",
                "json",
                "-o",
                str(report),
            ],
            timeout=600,
        )
    if result.returncode or not report.is_file() or not clean(json.loads(report.read_text()), lock):
        raise SystemExit("Android package audit failed or incomplete")


if __name__ == "__main__":
    main()
