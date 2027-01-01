"""Portable description shared by converter and encoder plans."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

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
