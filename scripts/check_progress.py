"""Check cross-references, coverage, evidence and status consistency without network access."""

import hashlib
import json
import re
import sys
from pathlib import Path
from xml.etree import ElementTree

ROOT = Path(__file__).resolve().parents[1]
ALLOWED = {"NOT_STARTED", "IN_PROGRESS", "IMPLEMENTED", "VERIFIED", "BLOCKED"}
GROUPS = {
    "ADD": 5,
    "CI": 3,
    "SEC": 2,
    "AND": 3,
    "MED": 2,
    "ENC": 6,
    "DATA": 2,
    "REL": 1,
    "SAF": 1,
    "CODEC": 2,
    "UI": 3,
    "LANG": 1,
    "CLOUD": 2,
    "QA": 1,
}


def require(ok, message):
    if not ok:
        raise ValueError(message)


def table(path):
    result = {}
    for line in path.read_text(encoding="utf-8").splitlines():
        if re.match(r"^\| [A-Z]+-\d+ \|", line):
            fields = [field.strip() for field in line.split("|")[1:-1]]
            key = fields[0]
            require(key not in result and all(fields), f"Duplicate or incomplete row: {key}")
            result[key] = fields[1:]
    return result


def validate(root=ROOT, apk=None):
    docs = root / "docs"
    for name in [
        "AGENTS",
        "HANDOFF",
        "DEVELOPMENT_STATUS",
        "TEST_REPORT",
        "DECISIONS",
        "REQUIREMENTS_TRACKER",
        "KNOWN_ISSUES",
        "README",
        "CONTRIBUTING",
        "ARCHITECTURE",
        "ROADMAP",
        "CHANGELOG",
    ]:
        require((root / f"{name}.md").is_file(), f"Missing {name}.md")
    for path in [*root.glob("*.md"), *docs.glob("*.md")]:
        for target in re.findall(
            r"\]\(([^)]+)\)|(?:src|href)=\"([^\"]+)\"", path.read_text(encoding="utf-8")
        ):
            link = (target[0] or target[1]).split("#", 1)[0]
            if link and not link.startswith(("https://", "http://", "mailto:")):
                destination = (path.parent / link).resolve()
                require(
                    destination.is_relative_to(root.resolve()) and destination.is_file(),
                    f"{path.name} broken link {link}",
                )
    require((docs / "TECHNICAL_SPEC.md").is_file(), "Missing addendum")
    tracker = table(root / "REQUIREMENTS_TRACKER.md")
    cases = table(docs / "ACCEPTANCE.md")
    expected = {f"QA-{i:03}" for i in range(1, 113)}
    tasks = {f"{name}-{i:02}" for name, n in GROUPS.items() for i in range(1, n + 1)}
    require(set(cases) == expected, "Missing acceptance scenario")
    plans = {f"PLAN-{i:02}" for i in range(1, 7)}
    notification = {f"NTF-{i:02}" for i in range(1, 5)}
    require(set(tracker) == expected | tasks | plans | notification, "Unexpected tracker identifiers")
    count = 0
    for k in tasks | plans | notification:
        row = tracker[k]
        require(
            len(row) == (5 if k in tasks else 3) and row[0] in {"P0", "P1", "P2"} and row[1] in ALLOWED, k
        )
        if row[1] == "BLOCKED":
            require("KI-" in row[-1], f"{k} missing blocker")
    for key in sorted(cases):
        owner, priority, status, title, evidence = tracker[key]
        scenario, verdict, detail = cases[key]
        require(owner in tasks and priority == tracker[owner][0], f"{key} inconsistent owner")
        require(
            status in ALLOWED
            and verdict in {"Пройдено на ПК", "Не проверено", "Не пройдено", "Пройдено на устройстве"},
            f"{key} unknown status",
        )
        verified = verdict.startswith("Пройдено")
        require((status == "VERIFIED") == verified, f"{key} inconsistent verdict")
        require(title == scenario.split(" <br>")[0] and evidence.startswith(detail), f"{key} stale proof")
        if status == "BLOCKED":
            require("KI-" in evidence, f"{key} missing blocker")
        count += int(verified)
    for name in ["docs/ACCEPTANCE.md", "DEVELOPMENT_STATUS.md", "TEST_REPORT.md"]:
        require(f"{count} из 112" in (root / name).read_text(encoding="utf-8"), f"{name} stale count")
    evidence = docs / "evidence"
    suite = ElementTree.parse(evidence / "pytest.xml").find("testsuite")
    require(
        suite is not None and len(suite.findall("testcase")) == int(suite.attrib["tests"]),
        "Invalid JUnit evidence",
    )
    bom = json.loads((evidence / "android.cdx.json").read_text(encoding="utf-8"))
    sha = bom["metadata"]["component"]["hashes"][0]["content"]
    for path in [root / "HANDOFF.md", root / "TEST_REPORT.md", evidence / "apk-inspection.txt"]:
        require(sha in path.read_text(encoding="utf-8"), f"{path.name} stale SHA-256")
    if apk:
        require(hashlib.sha256(Path(apk).read_bytes()).hexdigest() == sha, "Wrong APK for recorded checks")
    print(
        f"PASS {len(tasks)} tasks, {len(cases)} QA cases, {count} verified, {len(plans)} P2 items, documents and evidence"
    )


if __name__ == "__main__":
    validate(apk=sys.argv[1] if len(sys.argv) > 1 else None)
