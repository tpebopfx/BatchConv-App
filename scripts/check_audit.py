"""Require a fresh, complete and clean pip-audit report for every pinned package."""

import json
import re
import subprocess
import sys
from pathlib import Path


def _pin(name, version):
    if not isinstance(name, str) or not re.fullmatch(r"[a-zA-Z0-9][a-zA-Z0-9_.-]*", name):
        raise ValueError("invalid dependency name")
    if not isinstance(version, str) or not re.fullmatch(r"[a-zA-Z0-9_.+!-]+", version):
        raise ValueError("invalid dependency version")
    return re.sub(r"[-_.]+", "-", name.lower()), version


def inspect_report(data, lock):
    # Both lock formats are exact pins, optionally followed by pip-compile hash lines.
    expected = {}
    for raw in lock.splitlines():
        line = raw.strip()
        if not line or line.startswith(("#", "--hash=")):
            continue
        name, _, version = line.removesuffix("\\").strip().partition("==")
        name, version = _pin(name, version)
        if name in expected:
            raise ValueError("duplicate input package")
        expected[name] = version

    deps = data.get("dependencies") if isinstance(data, dict) else None
    if not expected or not isinstance(deps, list):
        raise ValueError("empty lock or missing dependencies")
    findings = []
    for dep in deps:
        if not isinstance(dep, dict) or dep.get("skip_reason") or not isinstance(dep.get("vulns"), list):
            raise ValueError("skipped dependency or malformed result")
        name, version = _pin(dep.get("name"), dep.get("version"))
        if expected.pop(name, None) != version:
            raise ValueError("unexpected, repeated or mismatched dependency")
        for advisory in dep["vulns"]:
            code = advisory.get("id") if isinstance(advisory, dict) else None
            if not isinstance(code, str) or not re.fullmatch(r"[a-zA-Z0-9_.-]+", code):
                raise ValueError("invalid advisory")
            findings.append(f"{name}=={version} {code}")
    if expected:
        raise ValueError(f"{len(expected)} missing dependencies")
    return findings


def clean(data, lock):
    try:
        return not inspect_report(data, lock)
    except ValueError:
        return False


def check_report(report, requirements, returncode=0):
    try:
        data = json.loads(report.read_text(encoding="utf-8"))
        findings = inspect_report(data, requirements.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        raise SystemExit(f"Incomplete audit (exit {returncode}): {exc}") from exc
    for finding in findings:
        print(f"Vulnerable dependency: {finding}", file=sys.stderr)
    if findings:
        raise SystemExit(f"Audit blocked: known vulnerabilities found = {len(findings)}")
    if returncode:
        raise SystemExit(f"Incomplete audit: scanner exited with {returncode}")
    print(f"Audit passed for {len(data['dependencies'])} dependencies")


def run_audit(requirements, report, *, installed=False):
    report.unlink(missing_ok=True)
    flags = ["--disable-pip", "--no-deps"] if installed else ["--require-hashes"]
    try:
        result = subprocess.run(
            [
                sys.executable,
                "-m",
                "pip_audit",
                *flags,
                "-r",
                str(requirements),
                "-f",
                "json",
                "-o",
                str(report),
            ],
            timeout=600,
        )
    except (OSError, subprocess.TimeoutExpired) as exc:
        raise SystemExit("Incomplete audit: scanner unavailable or timed out") from exc
    # pip-audit exits with 1 on a finding. Read that report before failing the job.
    check_report(report, requirements, result.returncode)


if __name__ == "__main__":
    if sys.argv[1:] == ["--run"]:
        run_audit(Path("requirements.lock"), Path("audit.json"))
    elif len(sys.argv) == 2:
        check_report(Path(sys.argv[1]), Path("requirements.lock"))
    else:
        raise SystemExit("Usage: check_audit.py --run | REPORT.json")
