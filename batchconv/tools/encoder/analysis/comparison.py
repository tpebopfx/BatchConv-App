from __future__ import annotations

from typing import Any

from batchconv.media.timing import frame_rates


def build_comparison(
    input_metadata: dict[str, Any], output_metadata: dict[str, Any], plan: dict[str, Any]
) -> dict[str, Any]:
    input_size = int(input_metadata.get("size_bytes") or 0)
    output_size = int(output_metadata.get("size_bytes") or 0)
    reduction = round((1 - output_size / input_size) * 100, 2) if input_size > 0 else None
    warnings = list(plan.get("warnings") or [])
    target_size = plan.get("target_size_bytes")
    target_deviation = None
    if isinstance(target_size, int) and target_size > 0:
        target_delta = output_size - target_size
        target_deviation = round(target_delta * 100 / target_size, 2) or 0.0
        # Exactly 5% is allowed. Compare the bytes before rounding the display value.
        if abs(target_delta) * 20 > target_size:
            warnings.append(
                f"Actual output differs from the target size by {target_delta:+d} bytes "
                "(outside ±5%). The target size is an estimate."
            )
    return {
        "input": {
            "size_bytes": input_size,
            "duration_seconds": input_metadata.get("duration_seconds"),
            "width": input_metadata.get("video", {}).get("display_width"),
            "height": input_metadata.get("video", {}).get("display_height"),
            "codec": input_metadata.get("video", {}).get("codec"),
            **frame_rates(input_metadata.get("video", {})),
        },
        "output": {
            "size_bytes": output_size,
            "duration_seconds": output_metadata.get("duration_seconds"),
            "width": output_metadata.get("video", {}).get("display_width"),
            "height": output_metadata.get("video", {}).get("display_height"),
            "codec": output_metadata.get("video", {}).get("codec"),
            **frame_rates(output_metadata.get("video", {})),
        },
        "size_change_percent": 100 * (output_size - input_size) / input_size
        if input_size > 0 and output_size > 0
        else None,
        "size_difference_bytes": output_size - input_size,
        "size_reduction_percent": reduction,
        "target_size_bytes": target_size,
        "target_deviation_percent": target_deviation,
        "quality_mode": plan.get("quality_mode"),
        "lossless": bool(plan.get("lossless")),
        "provider": plan.get("provider", "local"),
        "validation": "passed",
        "warnings": warnings,
        "options": plan.get("options") or {},
    }
