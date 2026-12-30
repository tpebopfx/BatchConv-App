"""Check the public v4 matrix against the original ordered ID/priority pairs, optionally using the TXT."""

import hashlib
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
# SHA-256 of the newline-separated "ID Pn" records from §14 of the owner's 2026-12-30 edition.
PRIORITIES = "62b585c5d4068f3a60cea618424855c3e99b63fae8060a4e723ba027d5458502"
STATES = ("VERIFIED", "IN_PROGRESS", "IMPLEMENTED", "BLOCKED", "NOT_STARTED")


def validate(matrix, tracker, issues, source=None):
    counts = defaultdict(Counter)
    pairs = []
    seen = set()
    for line in matrix.splitlines():
        if not re.match(r"^\| [A-Z]+-\d", line):
            continue
        fields = [x.strip() for x in line.strip("|").split("|")]
        if len(fields) != 6 or not all(fields):
            raise ValueError(f"Incomplete row {fields[0]}")
        key, priority, stage, status, _, detail = fields
        if key in seen or not re.fullmatch(r"[A-Z]+-\d{3}", key):
            raise ValueError(f"Duplicate or malformed ID {key}")
        if status not in STATES or not re.fullmatch(r"S[0-8]", stage):
            raise ValueError(f"Bad status or stage for {key}")
        blockers = re.findall(r"\bKI-\d+\b", detail)
        if (status == "BLOCKED" and not blockers) or any(
            not re.search(rf"\b{issue}\b", issues) for issue in blockers
        ):
            raise ValueError(f"Missing issue for {key}")
        seen.add(key)
        pairs.append((key, priority))
        counts[key.split("-")[0]].update([priority, status])
    payload = "\n".join(f"{key} {priority}" for key, priority in pairs).encode()
    if hashlib.sha256(payload).hexdigest() != PRIORITIES:
        raise ValueError("v4 ID, order or priority differs from §14")
    if source is not None and pairs != re.findall(r"^ ([A-Z]+-\d{3}) (P[01]) ", source, re.M):
        raise ValueError("Source specification differs")
    counts["Всего"] = sum(counts.values(), Counter())
    summary = tracker.split("## Дополнение №4 · исполнители", 1)[1].split("\n## ", 1)[0]
    for group, n in counts.items():
        rows = [line for line in summary.replace("**", "").splitlines() if line.startswith(f"| {group} ")]
        expected = [n["P0"] + n["P1"], n["P0"], n["P1"], *(n[state] for state in STATES)]
        if len(rows) != 1 or [int(x.strip()) for x in rows[0].split("|")[2:-1]] != expected:
            raise ValueError(f"Stale counts for {group}")
    return len(pairs)


if __name__ == "__main__":
    size = validate(
        (ROOT / "docs/REMOTE_QA.md").read_text(encoding="utf-8"),
        (ROOT / "REQUIREMENTS_TRACKER.md").read_text(encoding="utf-8"),
        (ROOT / "KNOWN_ISSUES.md").read_text(encoding="utf-8"),
        Path(sys.argv[1]).read_text(encoding="utf-8") if len(sys.argv) > 1 else None,
    )
    print(f"PASS: {size} v4 IDs, priorities, stages, issue references and summary")
