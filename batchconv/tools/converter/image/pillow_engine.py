from __future__ import annotations

import warnings
from pathlib import Path

from PIL import Image, ImageOps, UnidentifiedImageError

from batchconv.formats import IMAGE_READERS, FormatProfile


def convert_image(
    source: Path,
    destination: Path,
    profile: FormatProfile,
    max_pixels: int,
    cancel_event=None,
    original_name=None,
) -> tuple[int, int]:
    if cancel_event and cancel_event.is_set():
        raise InterruptedError("cancelled")
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("error", Image.DecompressionBombWarning)
            allowed = IMAGE_READERS.get(Path(original_name or source).suffix.lower())
            if original_name and not allowed:
                raise ValueError("invalid_image")
            with Image.open(
                source, formats=(allowed,) if allowed else tuple(IMAGE_READERS.values())
            ) as opened:
                if getattr(opened, "is_animated", False):
                    raise ValueError("animated_image_unsupported")
                if opened.width * opened.height > max_pixels:
                    raise ValueError("image_too_large")
                opened.load()
                if cancel_event and cancel_event.is_set():
                    raise InterruptedError("cancelled")
                image = ImageOps.exif_transpose(opened)
                output_format = profile.pillow_format
                if output_format is None:
                    raise ValueError("invalid_image_profile")
                save_options = {}
                icc_profile = opened.info.get("icc_profile")
                if icc_profile and output_format in {"PNG", "JPEG", "WEBP"}:
                    save_options["icc_profile"] = icc_profile
                if output_format in {"JPEG", "BMP"}:
                    rgba = image.convert("RGBA")
                    background = Image.new("RGBA", rgba.size, (255, 255, 255, 255))
                    image = Image.alpha_composite(background, rgba).convert("RGB")
                    if output_format == "JPEG":
                        save_options.update({"quality": 92, "optimize": True})
                elif output_format == "WEBP":
                    save_options.update({"quality": 90, "method": 4})
                image.save(destination, format=output_format, **save_options)
                return image.size
    except (Image.DecompressionBombError, Image.DecompressionBombWarning) as exc:
        raise ValueError("image_too_large") from exc
    except UnidentifiedImageError as exc:
        raise ValueError("invalid_image") from exc


def verify_image_output(output: Path, expected_format: str, size=None) -> None:
    if not output.is_file() or output.stat().st_size <= 0:
        raise RuntimeError("empty_output")
    with Image.open(output, formats=(expected_format,)) as image:
        image.verify()
    with Image.open(output, formats=(expected_format,)) as image:
        image.load()
        if image.format != expected_format or (size and image.size != size):
            raise RuntimeError("output_format_mismatch")
