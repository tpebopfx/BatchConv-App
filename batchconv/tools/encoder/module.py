import json
from dataclasses import replace

from ...encoder import EncoderError, build_encoder_profile, validate_encoder_options
from ..base import ExecutionPlan, ToolDescriptor


class Encoder:
    requires_probe = True
    descriptor = ToolDescriptor(
        "encoder",
        (
            "encoder_compatibility",
            "encoder_compress_quality",
            "encoder_compress_target",
            "encoder_lossless",
            "encoder_remux",
        ),
        ("video",),
        "nav.encoder",
    )

    def validate(self, spec):
        if spec.profile_id is not None:
            raise EncoderError("invalid_profile")
        return replace(spec, options=validate_encoder_options(spec.operation_id, dict(spec.options)))

    def requirements(self, spec):
        return "ffmpeg"

    def plan(self, spec, formats, analysis):
        if not analysis:
            raise EncoderError("invalid_media_file")
        profile, metadata = build_encoder_profile(formats, analysis, spec.operation_id, dict(spec.options))
        if metadata["options"].get("video_encoder") == "mpeg4" and not spec.allow_mpeg4:
            raise EncoderError("h264_encoder_unavailable")
        if profile.output_extension not in ("mp4", "mkv"):
            raise EncoderError("invalid_output_profile")
        return ExecutionPlan(profile, json.dumps(metadata, allow_nan=False, ensure_ascii=False))

    def run(self, profile, operation, context):
        return context.media(two_pass=operation == "encoder_compress_target")

    def verify(self, profile, candidate, context):
        context.verify_media()
