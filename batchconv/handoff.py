"""Portable, non-executable Colab jobs. No paths, commands or credentials."""

import hashlib
import uuid
from pathlib import Path

from .formats import AUDIO_DEMUXERS, IMAGE_INPUTS, VIDEO_DEMUXERS

PROFILES = {
    **{f"image_to_{key}": IMAGE_INPUTS for key in ["png", "jpeg", "bmp", "webp"]},
    **{f"audio_to_{key}": tuple(AUDIO_DEMUXERS) for key in ["wav", "flac", "aac", "mp3", "ogg_opus"]},
    **{f"video_{key}": tuple(VIDEO_DEMUXERS) for key in ["mp4_h264_aac", "mp4_mpeg4_aac", "webm_vp9_opus"]},
}


def describe_source(name, stream):
    digest = hashlib.sha256()
    count = 0
    while chunk := stream.read(1024 * 1024):
        count += len(chunk)
        if count > 524288000:
            raise ValueError("file_too_large")
        digest.update(chunk)
    if (
        not count
        or not name
        or name != Path(name).name
        or len(name) > 180
        or "\\" in name
        or not name.isprintable()
    ):
        raise ValueError("invalid_file")
    return dict(name=name, size_bytes=count, sha256=digest.hexdigest())


def converter_item(source, profile):
    if Path(source["name"]).suffix.lower() not in PROFILES.get(profile, ()):
        raise ValueError("unsupported_format")
    return dict(
        item_id=uuid.uuid4().hex, source=source, job={"type": "convert", "profile_id": profile}, options={}
    )


def encoder_item(source, mode, options):
    from .encoder import VIDEO_EXTENSIONS, validate_encoder_options

    if Path(source["name"]).suffix.lower() not in VIDEO_EXTENSIONS:
        raise ValueError("unsupported_format")
    return dict(
        item_id=uuid.uuid4().hex,
        source=source,
        job={"type": mode},
        options=validate_encoder_options(mode, options),
    )


def batch(items, locale):
    if locale not in ("ru", "en") or not 1 <= len(items) <= 20:
        raise ValueError("invalid_manifest")
    if sum(i["source"]["size_bytes"] for i in items) > 1073741824:
        raise ValueError("file_too_large")
    return dict(
        schema_version=2,
        created_by="BatchConv",
        provider="colab_notebook_manual_handoff",
        locale=locale,
        handoff_id=uuid.uuid4().hex,
        items=items,
        delivery={"zip_completed": True},
    )
