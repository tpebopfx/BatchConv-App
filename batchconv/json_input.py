"""Strict input for BatchConv control requests and portable job documents."""

import json
import math

CONTROL_BYTES = 64 * 1024
MANIFEST_BYTES = 256 * 1024


def _unique_object(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("duplicate_key")
        result[key] = value
    return result


def _invalid_number(_):
    raise ValueError("invalid_number")


def _check_tree(value, depth=0):
    if depth > 12:
        raise ValueError("invalid_nesting")
    if isinstance(value, dict):
        for key, item in value.items():
            key.encode("utf-8")
            _check_tree(item, depth + 1)
    elif isinstance(value, list):
        for item in value:
            _check_tree(item, depth + 1)
    elif isinstance(value, float) and not math.isfinite(value):
        raise ValueError("invalid_number")
    elif isinstance(value, str):
        value.encode("utf-8")  # Reject unpaired surrogates left by JSON escapes.


def read_object(raw: str | bytes, limit: int) -> dict:
    if len(raw) > limit:
        raise ValueError("document_too_large")
    if isinstance(raw, bytes):
        raw = raw.decode("utf-8")
    elif len(raw.encode("utf-8")) > limit:
        raise ValueError("document_too_large")
    try:
        obj = json.loads(raw, object_pairs_hook=_unique_object, parse_constant=_invalid_number)
    except RecursionError as exc:
        raise ValueError("invalid_nesting") from exc
    if not isinstance(obj, dict):
        raise ValueError("invalid_request")
    _check_tree(obj)
    return obj
