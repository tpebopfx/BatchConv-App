from ...core.errors import ContractError
from ...handoff import PROFILES
from ..base import ExecutionPlan, ToolDescriptor


class Converter:
    requires_probe = False
    descriptor = ToolDescriptor("converter", ("convert",), ("image", "audio", "video"), "nav.converter")

    def validate(self, spec):
        if spec.profile_id not in PROFILES:
            raise ContractError("invalid_profile")
        if spec.options or spec.allow_mpeg4:
            raise ContractError("invalid_options")
        return spec

    def requirements(self, spec):
        return "pillow" if spec.profile_id.startswith("image_to_") else "ffmpeg"

    def plan(self, spec, formats, analysis=None):
        profile = formats.get(spec.profile_id)
        if profile is None:
            raise ContractError("invalid_profile")
        if not formats.validate_input_extension(profile, spec.source.display_name):
            raise ContractError("unsupported_format")
        return ExecutionPlan(profile)

    def run(self, profile, operation, context):
        if profile.engine == "pillow":
            return context.image()
        if profile.engine != "ffmpeg":
            raise RuntimeError("unknown_converter")
        return context.media(two_pass=False)

    def verify(self, profile, candidate, context):
        if profile.engine == "pillow":
            context.verify_image(candidate)
        else:
            context.verify_media()
