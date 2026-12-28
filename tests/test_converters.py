import threading

import pytest
from PIL import Image

from batchconv.converters import convert_image, parse_ffmpeg_progress_line, verify_image_output
from batchconv.formats import FormatProfile


def profile(output_format: str, extension: str) -> FormatProfile:
    return FormatProfile(
        profile_id=f"image_to_{extension}",
        family="image",
        label=extension.upper(),
        output_extension=extension,
        output_mime="image/jpeg" if extension == "jpg" else f"image/{extension}",
        accepted_input_extensions=(".png",),
        engine="pillow",
        pillow_format=output_format,
    )


def test_parse_ffmpeg_progress_lines():
    assert parse_ffmpeg_progress_line("out_time_us=1234000\n") == ("out_time_us", "1234000")
    assert parse_ffmpeg_progress_line("progress=end") == ("progress", "end")
    assert parse_ffmpeg_progress_line("garbage") is None


def test_rgba_to_jpeg_is_real_jpeg_and_alpha_is_flattened(tmp_path):
    source = tmp_path / "input.png"
    output = tmp_path / "output.jpg.part"
    Image.new("RGBA", (12, 8), (255, 0, 0, 100)).save(source, "PNG")

    convert_image(source, output, profile("JPEG", "jpg"), max_pixels=1000)
    verify_image_output(output, "JPEG")

    with Image.open(output) as result:
        assert result.format == "JPEG"
        assert result.mode == "RGB"
        assert result.size == (12, 8)


def test_image_pixel_limit_prevents_decode(tmp_path):
    source = tmp_path / "input.png"
    output = tmp_path / "output.jpg.part"
    Image.new("RGB", (20, 20), "red").save(source)

    with pytest.raises(ValueError, match="image_too_large"):
        convert_image(source, output, profile("JPEG", "jpg"), max_pixels=100)
    assert not output.exists()


def test_cancelled_image_job_is_rejected_before_processing(tmp_path):
    source = tmp_path / "input.png"
    output = tmp_path / "output.png.part"
    Image.new("RGB", (2, 2), "red").save(source)
    cancel = threading.Event()
    cancel.set()

    with pytest.raises(InterruptedError):
        convert_image(source, output, profile("PNG", "png"), max_pixels=100, cancel_event=cancel)
