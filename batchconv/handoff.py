"""Portable, non-executable Colab jobs. No paths, commands or credentials."""

import hashlib
import uuid
from pathlib import Path

# Colab v2 is an explicit wire allowlist. Enabling a local format or decoder
# must not silently extend the set of inputs that a notebook accepts.
_IMAGE_INPUTS = (".png", ".jpg", ".jpeg", ".bmp", ".webp")
_AUDIO_INPUTS = (".wav", ".mp3", ".flac", ".aac", ".m4a", ".ogg", ".opus")
_VIDEO_INPUTS = (".mp4",)

PROFILES = {
    **{f"image_to_{key}": _IMAGE_INPUTS for key in ["png", "jpeg", "bmp", "webp"]},
    **{f"audio_to_{key}": _AUDIO_INPUTS for key in ["wav", "flac", "aac", "mp3", "ogg_opus"]},
    **{f"video_{key}": _VIDEO_INPUTS for key in ["mp4_h264_aac", "mp4_mpeg4_aac", "webm_vp9_opus"]},
}


class HandoffNameError(ValueError):
    pass


def portable_name(name):
    # Both wire schemas count characters. Colab also needs one filesystem component.
    if (
        not isinstance(name, str)
        or not 1 <= len(name) <= 180
        or not name.isprintable()
        or name in {".", ".."}
        or "/" in name
        or chr(92) in name
        or len(name.encode()) > 255
    ):
        raise HandoffNameError("handoff_filename")
    return name


def describe_source(name, stream):
    portable_name(name)
    digest = hashlib.sha256()
    count = 0
    while chunk := stream.read(1024 * 1024):
        count += len(chunk)
        if count > 524288000:
            raise ValueError("file_too_large")
        digest.update(chunk)
    if not count:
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


def checked_encoder_manifest(manifest):
    """Rebuild a complete v1 document without trusting its presentation plan."""
    from .encoder import build_colab_manifest

    if not isinstance(manifest, dict) or type(manifest.get("schema_version")) is not int:
        raise ValueError("unsupported_manifest_schema")
    if manifest["schema_version"] != 1:
        raise ValueError("unsupported_manifest_schema")
    if manifest.get("provider") != "colab_notebook_manual_handoff":
        raise ValueError("invalid_provider")
    source, job, options, plan = (manifest.get(k) for k in ("source", "job", "options", "plan"))
    if not all(isinstance(part, dict) for part in (source, job, options, plan)):
        raise ValueError("invalid_manifest")
    name, size = source.get("name"), source.get("size_bytes")
    if (
        not isinstance(name, str)
        or not name.isprintable()
        or len(name) > 180
        or "/" in name
        or "\\" in name
        or type(size) is not int
        or not 0 < size <= 524288000
        or not isinstance(job.get("type"), str)
    ):
        raise ValueError("invalid_source_or_job")
    safe = build_colab_manifest(name, size, job["type"], options, source.get("sha256"))
    if job.get("output_extension") != safe["job"]["output_extension"]:
        raise ValueError("invalid_container")
    warnings = plan.get("warnings")
    if (
        manifest.keys() != safe.keys()
        or manifest.get("created_by") != safe["created_by"]
        or manifest.get("notebook_url") != safe["notebook_url"]
        or source != safe["source"]
        or job != safe["job"]
        or options.keys() != safe["options"].keys()
        or plan.keys() != safe["plan"].keys()
        or not isinstance(plan.get("quality_mode"), str)
        or not isinstance(plan.get("lossless"), bool)
        or not isinstance(warnings, list)
        or len(warnings) > 10
        or any(not isinstance(text, str) or len(text) > 500 for text in warnings)
    ):
        raise ValueError("invalid_manifest")
    return safe
