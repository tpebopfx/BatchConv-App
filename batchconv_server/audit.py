"""Expand the shared lock before scanning. Some scanners ignore included files."""

import tempfile
from pathlib import Path

from scripts.check_audit import run_audit


def combined_lock():
    root = Path(__file__).resolve().parents[1]
    include = "-r ../requirements.lock"
    lines = (root / "batchconv_server/requirements.lock").read_text().splitlines()
    if lines.count(include) != 1:
        raise ValueError("shared dependency lock missing")
    lines[lines.index(include)] = (root / "requirements.lock").read_text()
    return "\n".join(lines) + "\n"


def main():
    with tempfile.TemporaryDirectory() as tmp:
        lock = Path(tmp) / "requirements.lock"
        lock.write_text(combined_lock())
        report = Path("reports/server-audit.json")
        report.parent.mkdir(exist_ok=True)
        run_audit(lock, report)


if __name__ == "__main__":
    main()
