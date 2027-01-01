"""Compare existing S2 call signatures in two isolated interpreters."""

import hashlib
import importlib
import inspect
import json
import subprocess
import sys
from pathlib import Path

# Supported compatibility names, not modules or helpers incidentally imported
# by a particular implementation of the Flask factory or the worker.
EXPORTS = {
    "api": "create_app runtime_report analyze_video",
    "converters": "convert_image verify_image_output run_ffmpeg verify_media_output parse_ffmpeg_progress_line",
    "database": "HistoryDatabase",
    "encoder": (
        "EncoderError TargetBitrate analyze_video build_colab_manifest build_comparison "
        "build_encoder_profile build_target_size_commands calculate_target_bitrate check_pass_stats "
        "detect_encoder_filters encoder_capabilities fit_even_dimensions frame_rates main_video_stream "
        "mpeg4_timing output_dimensions resolution_box resolution_choices validate_encoder_options"
    ),
    "formats": "FormatProfile FormatRegistry detect_ffmpeg_capabilities engine_path",
    "imports": "Entry Imports",
    "jobs": (
        "JobManager ManagerClosed utc_now resource_error safe_display_name path_is_inside file_identity "
        "convert_image verify_image_output verify_media_output run_ffmpeg verify_profile "
        "build_target_size_commands check_pass_stats"
    ),
    "requests": "Attempts control_payload",
}


def collect(root):
    sys.path.insert(0, str(root))
    signatures = {}
    for package, names in EXPORTS.items():
        module = importlib.import_module("batchconv." + package)
        assert Path(module.__file__).resolve().is_relative_to(root)
        for name in names.split():
            value = getattr(module, name)
            key = f"{package}.{name}"
            if inspect.isclass(value):
                if issubclass(value, Exception):
                    signatures[key] = "exception"
                    continue
                for attr, method in inspect.getmembers(value, inspect.isfunction):
                    if not attr.startswith("_"):
                        signatures[f"{key}.{attr}"] = str(inspect.signature(method))
            signatures[key] = str(inspect.signature(value))
    print(json.dumps(signatures, sort_keys=True))


def snapshot(folder):
    return json.loads(
        subprocess.check_output(
            [sys.executable, "-I", str(Path(__file__).resolve()), "--snapshot", str(folder)],
            timeout=60,
        )
    )


def compare(base):
    old = snapshot(base)
    new = snapshot(Path.cwd())
    differences = {
        name: (signature, new.get(name)) for name, signature in old.items() if new.get(name) != signature
    }
    assert not differences, differences
    digest = hashlib.sha256(json.dumps(old, sort_keys=True).encode()).hexdigest()
    print(
        json.dumps(
            {
                "packages": len(EXPORTS),
                "old_calls": len(old),
                "sha256": digest,
                "added": sorted(new.keys() - old.keys()),
            }
        )
    )


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("Assertions must be enabled")
    if len(sys.argv) == 3 and sys.argv[1] == "--snapshot":
        collect(Path(sys.argv[2]).resolve())
    elif len(sys.argv) == 2:
        compare(Path(sys.argv[1]).resolve())
    else:
        raise SystemExit("Usage: python docs/evidence/s216/public_calls.py BASE_DIR")
