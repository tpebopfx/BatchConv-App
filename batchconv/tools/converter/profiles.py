"""Known conversion plans are independent of installed codecs and transport policy."""

from collections.abc import Iterable
from types import MappingProxyType

from batchconv.formats import FormatProfile, FormatRegistry

from . import audio, video
from .image import formats as image


def index_profiles(profiles: Iterable[FormatProfile]) -> dict[str, FormatProfile]:
    entries = {}
    for profile in profiles:
        if profile.profile_id in entries:
            raise ValueError("duplicate_profile")
        entries[profile.profile_id] = profile
    return entries


# Keep the established order of the format picker. Importing this catalogue
# must not load Pillow plugins, probe the device or import the Colab adapter.
CATALOG = MappingProxyType(index_profiles((*image.PROFILES, *video.PROFILES, *audio.PROFILES)))


def available_profiles(runtime: FormatRegistry) -> dict[str, FormatProfile]:
    return index_profiles(
        (*image.profiles().values(), *video.profiles(runtime).values(), *audio.profiles(runtime).values())
    )
