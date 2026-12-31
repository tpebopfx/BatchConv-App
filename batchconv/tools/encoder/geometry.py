from __future__ import annotations

from fractions import Fraction

from batchconv.media.errors import EncoderError


def fit_even_dimensions(
    width: int,
    height: int,
    max_width: int,
    max_height: int,
    *,
    allow_upscale: bool = False,
    aspect: Fraction | None = None,
) -> tuple[int, int]:
    """Fit yuv420p inside both bounds, keeping the original display aspect ratio."""
    if min(width, height, max_width, max_height) < 2:
        raise EncoderError("invalid_dimensions")
    if not allow_upscale:
        max_width, max_height = min(width, max_width), min(height, max_height)
    # Round the bounds down first. Rounding the scaled output up can enlarge an odd source.
    x, y = max_width // 2 * 2, max_height // 2 * 2
    dar = aspect if aspect is not None else Fraction(width, height)
    if dar <= 0:
        raise EncoderError("invalid_dimensions")
    portrait = dar < 1
    if portrait:
        x, y, dar = y, x, 1 / dar

    # x is the long side. A one-pixel rounding error is at most 0.5% at 200 px.
    # Below that, anchor on the short side and refit the long side for thin frames.
    if x >= y * dar:
        x = round(y * dar / 2) * 2
    else:
        ideal = x / dar
        y = max(2, round(ideal / 2) * 2)
        if y * dar > x * Fraction(201, 200) and y * dar - x > 1:
            y -= 2
            if y < 2:
                raise EncoderError("invalid_dimensions")
        if y < 200:
            x = min(x, round(y * dar / 2) * 2)
    return (y, x) if portrait else (x, y)


def _display_aspect(video: dict) -> Fraction | None:
    """Use original pixel aspect before rounding display dimensions to whole pixels."""
    sar = video.get("sample_aspect_ratio")
    if not sar or sar in {"1:1", "unknown", "N/A", "0:1", "0:0"}:
        return None
    if not video.get("width") or not video.get("height"):
        return None
    try:
        ratio = Fraction(str(sar).replace(":", "/")) * video["width"] / video["height"]
    except (ValueError, ZeroDivisionError):
        return None
    if ratio <= 0:
        return None
    return 1 / ratio if video.get("rotation") in (90, 270) else ratio


def resolution_box(preset: str, width: int, height: int) -> tuple[int, int] | None:
    if preset == "source":
        return None
    boxes = {
        "2160p": (3840, 2160),
        "1440p": (2560, 1440),
        "1080p": (1920, 1080),
        "720p": (1280, 720),
        "480p": (854, 480),
        "360p": (640, 360),
    }
    if preset not in boxes:
        raise EncoderError("invalid_resolution")
    box_w, box_h = boxes[preset]
    if height > width:
        return box_h, box_w
    if width == height:
        side = min(box_w, box_h)
        return side, side
    return box_w, box_h


def output_dimensions(
    preset: str, width: int, height: int, *, aspect: Fraction | None = None
) -> tuple[int, int]:
    """One geometry calculation for the UI preview, local plan and Colab."""
    box = resolution_box(preset, width, height) or (width, height)
    return fit_even_dimensions(width, height, *box, aspect=aspect)


def resolution_choices(analysis: dict | None) -> dict[str, tuple[int, int]]:
    video = (analysis or {}).get("video") or {}
    width = video.get("display_width") or video.get("width")
    height = video.get("display_height") or video.get("height")
    if not width or not height or min(width, height) < 2:
        return {}
    choices = {}
    aspect = _display_aspect(video)
    for preset in ("source", "1080p", "720p", "480p", "360p"):
        try:
            size = output_dimensions(preset, width, height, aspect=aspect)
        except EncoderError as exc:
            if exc.code != "invalid_dimensions" or preset == "source":
                raise
            continue
        if size not in choices.values() and size[0] <= width and size[1] <= height:
            choices[preset] = size
    return choices
