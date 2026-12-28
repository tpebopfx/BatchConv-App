"""Deduplicate retries for one server instance without persisting upload data."""

import hashlib
import json
import re
import threading
from collections import OrderedDict
from functools import wraps

from flask import jsonify, make_response, request


class Attempts:
    def __init__(self):
        self.responses = OrderedDict()
        self.locks = [threading.Lock() for _ in range(32)]
        self.guard = threading.Lock()

    def once(self, fn):
        @wraps(fn)
        def create():
            data = request.get_json(silent=True) if request.is_json else request.form.to_dict()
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
                    return jsonify(body), status
                response = make_response(fn())
                if response.status_code == 202:
                    with self.guard:
                        self.responses[key] = digest.digest(), response.get_json(), response.status_code
                        if len(self.responses) > 1024:
                            self.responses.popitem(last=False)
                return response

        return create
