"""Regenerate the offline notebook and native translations, with stable ordering."""

import json
from pathlib import Path

root = Path(__file__).resolve().parents[1]
messages = json.loads((root / "ui/messages.json").read_text())
if messages["ru"].keys() != messages["en"].keys():
    raise ValueError("Divergent message catalogs")
files = {
    f"batchconv/{name}.py": (root / f"batchconv/{name}.py").read_text()
    for name in [
        "__init__",
        "formats",
        "verification",
        "converters",
        "encoder",
        "handoff",
        "json_input",
        "media/__init__",
        "media/errors",
        "media/ffmpeg",
        "media/probe",
        "media/profile",
        "media/timing",
        "tools/__init__",
        "tools/converter/__init__",
        "tools/converter/profiles",
        "tools/converter/ffmpeg_profiles",
        "tools/converter/audio/__init__",
        "tools/converter/audio/formats",
        "tools/converter/image/__init__",
        "tools/converter/image/formats",
        "tools/converter/image/pillow_engine",
        "tools/converter/video/__init__",
        "tools/converter/video/formats",
        "tools/encoder/__init__",
        "tools/encoder/analysis/__init__",
        "tools/encoder/analysis/comparison",
        "tools/encoder/analysis/geometry",
        "tools/encoder/analysis/source",
        "tools/encoder/bitrate",
        "tools/encoder/capabilities",
        "tools/encoder/comparison",
        "tools/encoder/execution/__init__",
        "tools/encoder/execution/two_pass",
        "tools/encoder/geometry",
        "tools/encoder/manifest",
        "tools/encoder/options",
        "tools/encoder/plan",
        "tools/encoder/planning/__init__",
        "tools/encoder/planning/bitrate",
        "tools/encoder/planning/builder",
        "tools/encoder/planning/matroska",
        "tools/encoder/planning/quality",
        "tools/encoder/planning/target_size",
        "tools/encoder/two_pass",
    ]
}
files["batchconv_encoder_worker.py"] = (root / "colab/encoder_worker.py").read_text()
for path in sorted((root / "colab").glob("*.schema.json")):
    files[path.name] = path.read_text()


def cell(kind, identifier, source):
    obj = dict(cell_type=kind, id=identifier, metadata={}, source=source.splitlines(True))
    if kind == "code":
        obj.update(execution_count=None, outputs=[])
    return obj


notebook = {
    "nbformat": 4,
    "nbformat_minor": 5,
    "metadata": {"kernelspec": {"name": "python3", "display_name": "Python 3", "language": "python"}},
    "cells": [
        cell(
            "markdown",
            "intro",
            """# BatchConv · Colab
**RU** Запускай ячейки сверху вниз. Загрузи только JSON, затем отдельно исходники. Файлы передаются Google. Проверь, что у тебя есть разрешение. Для больших файлов учитывай лимиты памяти сессии. Скачай результаты до отключения. Перезапусти последнюю ячейку для следующего задания.

**EN** Run in order. Upload only the JSON first, then select the source files. Google will process the files. Check permission and available memory. Download outputs before disconnecting. Rerun the last cell for a new job.
""",
        ),
        cell(
            "code",
            "check",
            """import importlib.util
import json
import os
import shutil
import sys
import tempfile
from pathlib import Path

from google.colab import files

for dependency in ["PIL", "jsonschema"]:
    if not importlib.util.find_spec(dependency):
        raise RuntimeError("Missing / Не установлено: " + dependency)
for binary in ["ffmpeg", "ffprobe"]:
    print(binary, shutil.which(binary))
""",
        ),
        cell(
            "code",
            "worker",
            """root = Path(tempfile.mkdtemp(prefix="BatchConv_"))
sources = """
            + repr(files)
            + """
for name, text in sources.items():
    destination = root / name
    destination.parent.mkdir(parents=True, exist_ok=True)
    destination.write_text(text, encoding="utf-8")
sys.path.insert(0, str(root))
spec = importlib.util.spec_from_file_location("worker", root / "batchconv_encoder_worker.py")
worker = importlib.util.module_from_spec(spec)
spec.loader.exec_module(worker)
""",
        ),
        cell(
            "code",
            "run",
            """from batchconv.json_input import MANIFEST_BYTES, read_object


def upload():
    destination = Path(tempfile.mkdtemp(dir=root))
    old = Path.cwd()
    try:
        os.chdir(destination)
        files.upload()
    finally:
        os.chdir(old)
    return [p for p in destination.iterdir() if p.is_file()]


print("Манифест / JSON manifest")
documents = upload()
if len(documents) != 1 or documents[0].stat().st_size > MANIFEST_BYTES:
    raise ValueError("Нужен один JSON / Select one JSON")
manifest = read_object(documents[0].read_bytes(), MANIFEST_BYTES)
version = manifest.get("schema_version")
if version not in (1, 2):
    raise ValueError("Проверь версию / Check version")
worker.check_schema(manifest, version)
print("Исходники / Select source files")
inputs = upload()
if version == 1:
    if len(inputs) != 1:
        raise ValueError("Выбери один файл / Select one file")
    report = worker.run_encoder(manifest, inputs[0], root / "exports")
    download = report["output_path"]
else:
    report = worker.run_batch(manifest, inputs, root / "exports")
    download = report.get("zip")
print(json.dumps(report, ensure_ascii=False, indent=2))
if download:
    files.download(download)
print("Отдельный файл / Individual file: files.download(report['items'][0]['output_path'])")
""",
        ),
    ],
}
(root / "colab/BatchConv_Encoder.ipynb").write_text(json.dumps(notebook, ensure_ascii=False, indent=1) + "\n")
