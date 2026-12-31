from __future__ import annotations

import re
import shutil
import subprocess
from dataclasses import dataclass
from pathlib import Path
from typing import Any


@dataclass(frozen=True, slots=True)
class FormatProfile:
    profile_id: str
    family: str
    label: str
    output_extension: str
    output_mime: str
    accepted_input_extensions: tuple[str, ...]
    engine: str
    pillow_format: str | None = None
    ffmpeg_args: tuple[str, ...] = ()
    muxer: str | None = None
    required_encoders: tuple[str, ...] = ()
    required_decoders: tuple[str, ...] = ()
    required_muxers: tuple[str, ...] = ()
    default_options: tuple[tuple[str, str | int | float], ...] = ()

    def public_dict(self, max_input_bytes: int = 500 * 1024 * 1024) -> dict[str, Any]:
        return {
            "id": self.profile_id,
            "family": self.family,
            "label": self.label,
            "output": self.output_extension,
            "mime": self.output_mime,
            "input_extensions": list(self.accepted_input_extensions),
            "input_mime_types": sorted(
                {
                    INPUT_MIME_MAP.get(ext, "application/octet-stream")
                    for ext in self.accepted_input_extensions
                }
            ),
            "max_input_bytes": int(max_input_bytes),
            "options": dict(self.default_options),
            "test_strategy": "pillow-verify" if self.engine == "pillow" else "ffmpeg-decode-after-encode",
            "enabled": True,
            "required_encoders": list(self.required_encoders),
            "required_decoders": list(self.required_decoders),
            "required_muxers": list(self.required_muxers),
        }


IMAGE_READERS = {".png": "PNG", ".jpg": "JPEG", ".jpeg": "JPEG", ".bmp": "BMP", ".webp": "WEBP"}
IMAGE_INPUTS = (".png", ".jpg", ".jpeg", ".bmp", ".webp")
INPUT_MIME_MAP = {
    ".png": "image/png",
    ".jpg": "image/jpeg",
    ".jpeg": "image/jpeg",
    ".bmp": "image/bmp",
    ".webp": "image/webp",
    ".mp4": "video/mp4",
    ".wav": "audio/wav",
    ".mp3": "audio/mpeg",
    ".flac": "audio/flac",
    ".aac": "audio/aac",
    ".m4a": "audio/mp4",
    ".ogg": "audio/ogg",
    ".opus": "audio/opus",
}
VIDEO_DEMUXERS = {".mp4": "mov"}
AUDIO_DEMUXERS = {
    ".wav": "wav",
    ".mp3": "mp3",
    ".flac": "flac",
    ".aac": "aac",
    ".m4a": "mov",
    ".ogg": "ogg",
    ".opus": "ogg",
}
AUDIO_INPUT_DECODERS = {
    ".wav": {"pcm_s16le"},
    ".mp3": {"mp3", "mp3float"},
    ".flac": {"flac"},
    ".aac": {"aac"},
    ".m4a": {"aac"},
    ".ogg": {"vorbis", "opus"},
    ".opus": {"opus"},
}


def _ffmpeg_text(executable: str, option: str) -> str:
    try:
        result = subprocess.run(
            [executable, "-hide_banner", option],
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            timeout=12,
            check=False,
        )
        return (result.stdout or "") if result.returncode == 0 else ""
    except (OSError, subprocess.SubprocessError):
        return ""


def engine_path(name):
    import os

    if "ANDROID_ARGUMENT" not in os.environ:
        return shutil.which(name)
    try:
        from jnius import autoclass

        info = autoclass("org.kivy.android.PythonActivity").mActivity.getApplicationInfo()
        root = Path(str(info.nativeLibraryDir)).resolve()
        path = root / f"lib{name}bin.so"
        if path.resolve().parent == root and path.is_file() and os.access(path, os.X_OK):
            return str(path)
    except Exception:
        return None
    return None


def detect_ffmpeg_capabilities(
    executable: str | None = None,
) -> tuple[str | None, set[str], set[str], set[str], set[str]]:
    path = executable or engine_path("ffmpeg")
    if not path or not Path(path).is_file():
        return None, set(), set(), set(), set()
    if not _ffmpeg_text(path, "-version").startswith("ffmpeg version"):
        return None, set(), set(), set(), set()
    encoder_output = _ffmpeg_text(path, "-encoders")
    decoder_output = _ffmpeg_text(path, "-decoders")
    muxer_output = _ffmpeg_text(path, "-muxers")
    demuxer_output = _ffmpeg_text(path, "-demuxers")
    encoders: set[str] = set()
    decoders: set[str] = set()
    muxers: set[str] = set()
    demuxers: set[str] = set()
    for line in encoder_output.splitlines():
        match = re.match(r"\s*[VAS\.][A-Z\.]{5}\s+([A-Za-z0-9_+-]+)(?=\s|$)", line)
        if match:
            encoders.add(match.group(1))
    for line in decoder_output.splitlines():
        match = re.match(r"\s*[VAS\.][A-Z\.]{5}\s+([A-Za-z0-9_+-]+)(?=\s|$)", line)
        if match:
            decoders.add(match.group(1))
    for line in muxer_output.splitlines():
        parts = line.split()
        if len(parts) >= 2 and set(parts[0]).issubset({"D", "E"}) and "E" in parts[0]:
            muxers.update(parts[1].split(","))
    for line in demuxer_output.splitlines():
        parts = line.split()
        if len(parts) >= 2 and set(parts[0]).issubset({"D", "E"}) and "D" in parts[0]:
            demuxers.update(parts[1].split(","))
    return path, encoders, decoders, muxers, demuxers


class FormatRegistry:
    """Advertises only codecs and image formats present in this runtime."""

    def __init__(
        self,
        ffmpeg_path: str | None = None,
        encoders: set[str] | None = None,
        muxers: set[str] | None = None,
        demuxers: set[str] | None = None,
        decoders: set[str] | None = None,
    ):
        self.ffmpeg_path, found_encoders, found_decoders, found_muxers, found_demuxers = (
            detect_ffmpeg_capabilities(ffmpeg_path)
        )
        self.encoders = set(encoders if encoders is not None else found_encoders)
        self.decoders = set(decoders if decoders is not None else found_decoders)
        self.muxers = set(muxers if muxers is not None else found_muxers)
        self.demuxers = set(demuxers if demuxers is not None else found_demuxers)
        self._profiles = self._build_profiles()

    def _build_profiles(self) -> dict[str, FormatProfile]:
        from .tools.converter import audio, video
        from .tools.converter.image import formats as image

        return {**image.profiles(), **video.profiles(self), **audio.profiles(self)}

    def get(self, profile_id: str) -> FormatProfile | None:
        return self._profiles.get(profile_id)

    def all(self) -> list[FormatProfile]:
        return list(self._profiles.values())

    def public_payload(self, max_input_bytes: int = 500 * 1024 * 1024) -> dict[str, Any]:
        groups: dict[str, list[dict[str, Any]]] = {"image": [], "audio": [], "video": []}
        for profile in self.all():
            groups.setdefault(profile.family, []).append(profile.public_dict(max_input_bytes))
        return {
            "groups": groups,
            "profiles": [profile.public_dict(max_input_bytes) for profile in self.all()],
            "ffmpeg_available": bool(self.ffmpeg_path),
            "ffmpeg_input_demuxers": sorted(self.demuxers),
        }

    def validate_input_extension(self, profile: FormatProfile, filename: str) -> bool:
        suffix = Path(filename).suffix.lower()
        return suffix in profile.accepted_input_extensions
