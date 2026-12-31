"""Translate legacy requests to the registered tools without changing the HTTP contract."""

from __future__ import annotations

import shutil
import uuid
from contextlib import contextmanager

from ..compute.base import ExecutingProvider, ManualHandoffProvider
from ..compute.colab_handoff import ColabNotebookProvider
from ..compute.local import LocalComputeProvider
from ..compute.preparation import LocalSource
from ..compute.registry import ProviderRegistry
from ..core.errors import ContractError
from ..core.models import AssetRef, JobRef, JobSpec
from ..encoder import EncoderError
from ..tools.converter.validation import validate_upload


class JobService:
    def __init__(self, manager, probe):
        self.manager = manager
        self.settings = manager.settings
        self.tools = manager.tools
        self.providers = ProviderRegistry(
            (
                LocalComputeProvider(
                    bool(manager.registry.ffmpeg_path), formats=manager.registry, manager=manager, probe=probe
                ),
                ColabNotebookProvider(),
            )
        )

    @property
    def local(self) -> ExecutingProvider:
        return self.providers.resolve("local", "local")

    @property
    def manual(self) -> ManualHandoffProvider:
        return self.providers.resolve("colab_notebook", "manual_handoff")

    @contextmanager
    def lease(self, key, name):
        imports = self.manager.imports
        holder = "request:" + uuid.uuid4().hex
        try:
            path = imports.acquire(key, holder, name)
        except ValueError as exc:
            raise ContractError(str(exc)) from exc
        try:
            yield path
        finally:
            imports.release(key, holder)

    def imported_item(self, key, display_name, item):
        with self.lease(key, display_name) as path, path.open("rb") as stream:
            return self.handoff_item(self.manual.describe(item["name"], stream), item)

    def analyze(self, path, name):
        return self.local.analyze(path, name)

    def upload_conversion(self, name, profile, path, stream):
        source = LocalSource.receive(self.settings, path, name, stream)
        return self._convert(profile, source, retain_import=False)

    def convert(self, name, profile, path, size, *, retain_import=False):
        source = LocalSource.capture(self.settings, path, name, size)
        return self._convert(profile, source, retain_import=retain_import)

    def _convert(self, profile, source, *, retain_import):
        valid, error = validate_upload(
            source.path, source.asset.display_name, profile, self.settings.max_image_pixels
        )
        if not valid:
            raise ValueError(error or "invalid_file")
        spec = JobSpec("converter", "convert", source.asset, profile.profile_id)
        local = self.local
        prepared = local.prepare(spec, source, retain_import=retain_import)
        return local.submit(prepared).ref

    def encode(self, path, name, size, operation, options, allow_mpeg4):
        local = self.local
        try:
            source = LocalSource.capture(self.settings, path, name, size)
            spec = JobSpec("encoder", operation, source.asset, options=options, allow_mpeg4=allow_mpeg4)
            prepared = local.prepare(spec, source)
            if shutil.disk_usage(self.settings.import_dir).free < self.settings.min_free_bytes * 2:
                raise EncoderError("insufficient_storage")
            return local.submit(prepared)
        except ContractError as exc:
            raise self._encoder_error(exc) from exc

    @staticmethod
    def _encoder_error(exc):
        if exc.code in ("unknown_operation", "invalid_identifier"):
            return EncoderError("invalid_encoder_job_type")
        if exc.code == "source_unavailable":
            return EncoderError("invalid_media_file")
        return EncoderError("invalid_encoder_options")

    def single_handoff(self, path, name, size, operation, options):
        try:
            source = LocalSource.capture(self.settings, path, name, size)
            spec = JobSpec("encoder", operation, source.asset, options=options)
            return self.manual.single(self.tools.normalize(spec))
        except ContractError as exc:
            raise self._encoder_error(exc) from exc

    def handoff_item(self, source, item):
        asset = AssetRef(uuid.uuid4().hex, source["name"], source["size_bytes"], source["sha256"])
        if "job_type" in item:
            spec = JobSpec("encoder", item["job_type"], asset, options=item.get("options", {}))
        else:
            spec = JobSpec("converter", "convert", asset, item["profile_id"])
        return self.tools.normalize(spec)

    def bundle(self, specs, locale):
        return self.manual.bundle(specs, locale)

    def status(self, job_id):
        try:
            return self.local.legacy_status(JobRef("local", job_id))
        except ContractError:
            return None

    def control(self, job_id, action):
        try:
            return self.local.control(JobRef("local", job_id), action)
        except ContractError:
            return False, "job_not_found"

    def result(self, job_id):
        try:
            return self.local.artifact(JobRef("local", job_id))
        except ContractError:
            return None
