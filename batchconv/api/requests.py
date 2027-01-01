"""Deduplicate retries for one server instance without persisting upload data."""

import hashlib
import json
import re
import threading
from collections import OrderedDict
from functools import wraps

from flask import g, jsonify, make_response, request

from ..json_input import CONTROL_BYTES, read_object

_ENCODER_FIELDS = {"input_id", "original_name", "job_type", "options"}
_CONTROL_FIELDS = {
    "create_encoder_job": _ENCODER_FIELDS | {"client_request_id", "allow_mpeg4"},
    "create_colab_manifest": _ENCODER_FIELDS,
    "analyze_native_encoder_import": {"import_id", "original_name", "provider"},
    "create_job_from_native_import": {
        "import_id",
        "original_name",
        "profile_id",
        "retain",
        "client_request_id",
    },
    "create_archive": {"job_ids"},
    "control_job": {"action"},
}


def control_payload() -> dict | None:
    """Read a small control body once, after authorization and before any import lease."""
    fields = _CONTROL_FIELDS.get(request.endpoint)
    if fields is None:
        return None
    if not request.is_json:
        raise ValueError("invalid_request")
    request.max_content_length = min(CONTROL_BYTES, request.max_content_length)
    data = read_object(request.get_data(cache=False), CONTROL_BYTES)
    if data.keys() - fields:
        raise ValueError("invalid_request")
    for key in ("retain", "allow_mpeg4"):
        if key in data and not isinstance(data[key], bool):
            raise ValueError("invalid_request")
    for key in ("original_name", "client_request_id"):
        if key in data and not isinstance(data[key], str):
            raise ValueError("invalid_request")
    return data


class Attempts:
    def __init__(self, has_job):
        self.has_job = has_job
        self.responses = OrderedDict()
        self.locks = [threading.Lock() for _ in range(32)]
        self.guard = threading.Lock()

    def once(self, fn):
        @wraps(fn)
        def create():
            data = g.control_payload if request.is_json else request.form.to_dict()
            data = data if isinstance(data, dict) else {}
            key = request.headers.get("Idempotency-Key") or data.get("client_request_id")
            if key is None:
                return fn()
            if not isinstance(key, str) or not re.fullmatch("[A-Za-z0-9_-]{1,96}", key):
                return jsonify(error="invalid_request"), 400
            digest = hashlib.sha256(json.dumps([request.path, data], sort_keys=True).encode())
            for upload in request.files.values():
                digest.update((upload.filename or "").encode())
                for block in iter(lambda upload=upload: upload.stream.read(1048576), b""):
                    digest.update(block)
                upload.stream.seek(0)
            with self.locks[hash(key) % len(self.locks)]:
                with self.guard:
                    previous = self.responses.get(key)
                if previous:
                    fingerprint, body, status = previous
                    if digest.digest() != fingerprint:
                        return jsonify(error="request_conflict"), 409
                    if not self.has_job(body["job_id"]):
                        return jsonify(error="job_removed"), 410
                    return jsonify(body), status
                response = make_response(fn())
                if response.status_code == 202:
                    with self.guard:
                        self.responses[key] = digest.digest(), response.get_json(), response.status_code
                        if len(self.responses) > 1024:
                            self.responses.popitem(last=False)
                return response

        return create
