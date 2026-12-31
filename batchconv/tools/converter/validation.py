"""Validate private copies before submitting them to the local queue."""

import warnings
from pathlib import Path

from PIL import Image, UnidentifiedImageError

IMAGE_EXT_FORMATS = {
    ".png": {"PNG"},
    ".jpg": {"JPEG"},
    ".jpeg": {"JPEG"},
    ".bmp": {"BMP"},
    ".webp": {"WEBP"},
}


def valid_media_signature(path: Path, extension: str) -> bool:
    try:
        with path.open("rb") as stream:
            head = stream.read(4096)
    except OSError:
        return False
    if not head:
        return False
    if extension in {".mp4", ".mov", ".m4v", ".m4a", ".3gp"}:
        return len(head) >= 12 and b"ftyp" in head[4:64]
    if extension in {".mkv", ".webm"}:
        return head.startswith(bytes.fromhex("1A45DFA3"))
    if extension == ".avi":
        return head.startswith(b"RIFF") and b"AVI " in head[:16]
    if extension == ".wav":
        return head.startswith(b"RIFF") and b"WAVE" in head[:16]
    if extension == ".flac":
        return head.startswith(b"fLaC")
    if extension in {".ogg", ".opus"}:
        return head.startswith(b"OggS")
    if extension == ".mp3":
        return head.startswith(b"ID3") or (len(head) > 1 and head[0] == 0xFF and (head[1] & 0xE0) == 0xE0)
    if extension == ".aac":
        return len(head) > 1 and head[0] == 0xFF and (head[1] & 0xF6) == 0xF0
    if extension == ".ts":
        return len(head) > 376 and head[0] == 0x47 and head[188] == 0x47
    if extension in {".mpg", ".mpeg"}:
        return head.startswith(b"\x00\x00\x01")
    if extension == ".m2ts":
        return len(head) > 384 and head[4] == 0x47 and head[196] == 0x47
    if extension == ".wma":
        return head.startswith(bytes.fromhex("3026B2758E66CF11A6D900AA0062CE6C"))
    if extension == ".ape":
        return head.startswith(b"MAC ")
    if extension == ".ac3":
        return len(head) > 2 and head[:2] == b"\x0b\x77"
    return False


def validate_upload(path: Path, original_name: str, profile, max_pixels: int) -> tuple[bool, str | None]:
    extension = Path(original_name).suffix.lower()
    if extension not in profile.accepted_input_extensions:
        return False, "unsupported_format"
    if profile.family == "image":
        try:
            with warnings.catch_warnings():
                warnings.simplefilter("error", Image.DecompressionBombWarning)
                with Image.open(path, formats=tuple(IMAGE_EXT_FORMATS[extension])) as image:
                    if image.format not in IMAGE_EXT_FORMATS.get(extension, set()):
                        return False, "format_extension_mismatch"
                    if image.width * image.height > max_pixels:
                        return False, "image_too_large"
                    if getattr(image, "is_animated", False):
                        return False, "animated_image_unsupported"
                    image.verify()
        except (MemoryError, Image.DecompressionBombError, Image.DecompressionBombWarning):
            return False, "image_too_large"
        except (UnidentifiedImageError, OSError, SyntaxError, ValueError):
            return False, "invalid_file"
        return True, None
    if not valid_media_signature(path, extension):
        return False, "invalid_file"
    return True, None
