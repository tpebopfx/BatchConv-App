from PIL import Image

from batchconv.formats import IMAGE_INPUTS, FormatProfile


def profiles() -> dict[str, FormatProfile]:
    profiles = {}
    Image.init()
    image_saves = set(Image.SAVE.keys())
    image_input_caps = set(Image.registered_extensions().keys())
    accepted = tuple(ext for ext in IMAGE_INPUTS if ext in image_input_caps)
    if accepted:
        image_profiles = [
            FormatProfile(
                "image_to_png",
                "image",
                "PNG",
                "png",
                "image/png",
                accepted,
                "pillow",
                pillow_format="PNG",
            ),
            FormatProfile(
                "image_to_jpeg",
                "image",
                "JPEG",
                "jpg",
                "image/jpeg",
                accepted,
                "pillow",
                pillow_format="JPEG",
                default_options=(("quality", 92), ("alpha_background", "#ffffff")),
            ),
            FormatProfile(
                "image_to_bmp",
                "image",
                "BMP",
                "bmp",
                "image/bmp",
                accepted,
                "pillow",
                pillow_format="BMP",
            ),
        ]
        for profile in image_profiles:
            if profile.pillow_format in image_saves:
                profiles[profile.profile_id] = profile
        if "WEBP" in image_saves:
            profiles["image_to_webp"] = FormatProfile(
                "image_to_webp",
                "image",
                "WEBP",
                "webp",
                "image/webp",
                accepted,
                "pillow",
                pillow_format="WEBP",
                default_options=(("quality", 90), ("method", 4)),
            )

    return profiles
