"""p4a hook. Normalize the single Groovy namespace assignment before Gradle runs."""

import re
from pathlib import Path


def before_apk_assemble(_toolchain):
    # p4a runs this hook in the generated distribution for both debug and release.
    path = Path("build.gradle")
    original = path.read_text(encoding="utf-8")
    pattern = r"""(?m)^([ \t]*namespace)[ \t]+(['"]org\.batchconv\.batchconv['"])[ \t]*$"""
    changed, count = re.subn(pattern, r"\1 = \2", original)
    if count > 1:
        raise ValueError("Multiple Android namespaces in the generated build script")
    if count:
        path.write_text(changed, encoding="utf-8")
