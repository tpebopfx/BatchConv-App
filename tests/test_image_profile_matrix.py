from __future__ import annotations

import pytest
from PIL import Image

from batchconv.converters import convert_image, verify_image_output
from batchconv.formats import FormatRegistry

SOURCE_FORMATS = {
    ".png": "PNG",
    ".jpg": "JPEG",
    ".jpeg": "JPEG",
    ".bmp": "BMP",
    ".webp": "WEBP",
}


@pytest.mark.parametrize("source_extension", list(SOURCE_FORMATS))
def test_each_advertised_image_output_works_from_each_supported_input(tmp_path, source_extension):
    registry = FormatRegistry(ffmpeg_path=None, encoders=set(), muxers=set())
    profiles = [profile for profile in registry.all() if profile.family == "image"]
    if not any(source_extension in profile.accepted_input_extensions for profile in profiles):
        pytest.skip(f"Pillow input decoder is unavailable for {source_extension}")
    source_format = SOURCE_FORMATS[source_extension]
    source = tmp_path / f"input{source_extension}"
    Image.new("RGBA", (24, 16), (40, 100, 200, 128)).convert("RGB").save(source, format=source_format)

    for profile in profiles:
        if source_extension not in profile.accepted_input_extensions:
            continue
        destination = tmp_path / f"{profile.profile_id}.{profile.output_extension}.part"
        convert_image(source, destination, profile, max_pixels=10_000)
        verify_image_output(destination, profile.pillow_format or "")
        assert destination.stat().st_size > 0
