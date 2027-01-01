from dataclasses import replace

from batchconv.media.profile import FormatProfile

IMAGE_READERS = {".png": "PNG", ".jpg": "JPEG", ".jpeg": "JPEG", ".bmp": "BMP", ".webp": "WEBP"}
IMAGE_INPUTS = (".png", ".jpg", ".jpeg", ".bmp", ".webp")

PROFILES = (
    FormatProfile(
        "image_to_png", "image", "PNG", "png", "image/png", IMAGE_INPUTS, "pillow", pillow_format="PNG"
    ),
    FormatProfile(
        "image_to_jpeg",
        "image",
        "JPEG",
        "jpg",
        "image/jpeg",
        IMAGE_INPUTS,
        "pillow",
        pillow_format="JPEG",
        default_options=(("quality", 92), ("alpha_background", "#ffffff")),
    ),
    FormatProfile(
        "image_to_bmp", "image", "BMP", "bmp", "image/bmp", IMAGE_INPUTS, "pillow", pillow_format="BMP"
    ),
    FormatProfile(
        "image_to_webp",
        "image",
        "WEBP",
        "webp",
        "image/webp",
        IMAGE_INPUTS,
        "pillow",
        pillow_format="WEBP",
        default_options=(("quality", 90), ("method", 4)),
    ),
)


def profiles() -> dict[str, FormatProfile]:
    from PIL import Image

    Image.init()
    extensions = Image.registered_extensions()
    accepted = tuple(ext for ext in IMAGE_INPUTS if ext in extensions)
    if not accepted:
        return {}
    return {
        profile.profile_id: replace(profile, accepted_input_extensions=accepted)
        for profile in PROFILES
        if profile.pillow_format in Image.SAVE
    }
