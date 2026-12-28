"""Fail closed when pip-audit skips a locked dependency or returns incomplete data."""

import json
import re
import sys
from pathlib import Path


def clean(data, lock):
    expected = set(re.findall(r"^([\w-]+)==(\S+)", lock, re.M))
    deps = data.get("dependencies", [])
    return (
        bool(expected)
        and {(d.get("name", "").lower(), d.get("version")) for d in deps} == expected
        and all(d.get("vulns") == [] and not d.get("skip_reason") for d in deps)
    )


if __name__ == "__main__" and not clean(
    json.loads(Path(sys.argv[1]).read_text()), Path("requirements.lock").read_text()
):
    raise SystemExit("Incomplete audit or known vulnerabilities")
