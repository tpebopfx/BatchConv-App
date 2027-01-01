from __future__ import annotations

import re
from pathlib import Path

from batchconv.formats import FormatProfile
from batchconv.media.errors import EncoderError


def check_pass_stats(prefix: Path, encoder: str, cancel_event=None) -> None:
    """Fail before pass two when the private statistics are missing or truncated."""
    path = prefix.with_name(prefix.name + "-0.log")
    try:
        if path.is_symlink() or not path.is_file():
            raise EncoderError("pass_stats_invalid")
        with path.open("rb") as stream:
            if encoder == "libx264":
                header = stream.readline(65536)
                if not header.startswith(b"#options: ") or not header.endswith(b"\n"):
                    raise EncoderError("pass_stats_invalid")
                if b"mbtree=1" in header:
                    tree = path.with_name(path.name + ".mbtree")
                    if tree.is_symlink() or not tree.is_file() or tree.stat().st_size == 0:
                        raise EncoderError("pass_stats_invalid")
            frames = 0
            while row := stream.readline(65536):
                if cancel_event and cancel_event.is_set():
                    raise InterruptedError("cancelled")
                if not re.match(rb"^in:\d+ out:\d+ type:", row) or not row.rstrip().endswith(b";"):
                    raise EncoderError("pass_stats_invalid")
                frames += 1
            if frames == 0:
                raise EncoderError("pass_stats_invalid")
    except InterruptedError:
        raise
    except OSError as exc:
        raise EncoderError("pass_stats_invalid") from exc


def build_target_size_commands(
    executable: str,
    source: Path,
    partial_output: Path,
    passlog_path: Path,
    profile: FormatProfile,
) -> tuple[list[str], list[str]]:
    """Build deterministic FFmpeg two-pass argv. Only validated server paths/options enter here."""
    args = list(profile.ffmpeg_args)
    # Remove output-only audio and faststart options from pass 1.
    pass1 = [
        executable,
        "-hide_banner",
        "-loglevel",
        "error",
        "-nostdin",
        "-y",
        "-protocol_whitelist",
        "file,pipe",
        "-i",
        str(source),
    ]
    preset_args = ["-preset", args[args.index("-preset") + 1]] if "-preset" in args else []
    video_map = args[args.index("-map") + 1]
    pass1 += [
        "-map",
        video_map,
        *(["-fps_mode", "passthrough"] if "-fps_mode" in args else []),
        *(
            ["-enc_time_base:v", args[args.index("-enc_time_base:v") + 1]]
            if "-enc_time_base:v" in args
            else []
        ),
        "-vf",
        args[args.index("-vf") + 1],
        "-c:v",
        args[args.index("-c:v") + 1],
        *preset_args,
        "-b:v",
        args[args.index("-b:v") + 1],
        "-pix_fmt",
        "yuv420p",
        "-pass",
        "1",
        "-passlogfile",
        str(passlog_path),
        "-an",
        "-f",
        "null",
        "-",
    ]
    pass2 = [
        executable,
        "-hide_banner",
        "-loglevel",
        "error",
        "-nostdin",
        "-y",
        "-protocol_whitelist",
        "file,pipe",
        "-i",
        str(source),
    ]
    pass2 += [*args, "-pass", "2", "-passlogfile", str(passlog_path), "-f", "mp4", str(partial_output)]
    return pass1, pass2
