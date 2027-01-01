"""Check S2 and the current notebook against manifests from the opposite version."""

import json
import runpy
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

HELPERS = Path(__file__).resolve().parents[3] / "tests/contracts"


def fixtures(root):
    sys.path.insert(0, str(root))
    runpy.run_path(str(HELPERS / "test_notebook.py"))["fixtures"](Path.cwd())
    assert Path(sys.modules["batchconv"].__file__).resolve().parent.parent == root


def check(sender, recipient):
    with tempfile.TemporaryDirectory() as temp:
        subprocess.run(
            [sys.executable, "-I", str(Path(__file__).resolve()), "--sender", str(sender)],
            check=True,
            cwd=temp,
            timeout=65,
        )
        shutil.copy(recipient / "colab/BatchConv_Encoder.ipynb", temp)
        result = json.loads(
            subprocess.check_output(
                [sys.executable, "-I", str(HELPERS / "offline_cells.py")],
                cwd=temp,
                timeout=150,
            )
        )
        assert result == {"scenarios": 7, "python_socket_events": 0, "seccomp": True}
        return result


if __name__ == "__main__":
    if not __debug__ or not sys.platform.startswith("linux"):
        raise SystemExit("Run on Linux with assertions enabled")
    if len(sys.argv) == 3 and sys.argv[1] == "--sender":
        fixtures(Path(sys.argv[2]).resolve())
    elif len(sys.argv) == 2:
        base = Path(sys.argv[1]).resolve()
        current = Path.cwd()
        assert current != base
        print(json.dumps({"from_base": check(base, current), "to_base": check(current, base)}))
    else:
        raise SystemExit("Usage: python docs/evidence/s216/cross_notebook.py BASE_DIR")
