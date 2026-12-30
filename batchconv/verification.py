"""Verify the actual media, including all selected streams, before publication."""

import subprocess
import threading
from pathlib import Path
from tempfile import TemporaryFile

from .encoder import _probe_with_ffprobe, analyze_video, build_comparison, frame_rates, main_video_stream
from .formats import engine_path


def require(condition):
    if not condition:
        raise ValueError("output_verification_failed")


def verify_geometry(video, options):
    require((video.get("width"), video.get("height")) == (options["output_width"], options["output_height"]))
    require(video["rotation"] == 0 and video["sample_aspect_ratio"] in {"1:1", "unknown"})
    require(video["codec"] == {"libx264": "h264", "mpeg4": "mpeg4"}[options["video_encoder"]])
    require(video["pixel_format"] == "yuv420p")
    if options.get("fps", "source") != "source":
        require(abs((video["fps"] or 0) - options["fps"]) < 0.1)
    if options.get("hdr_to_sdr") and options.get("filter_chain", "").startswith("zscale"):
        require(video["color_transfer"] == video["color_primaries"] == video["color_space"] == "bt709")


def decoded_hash(executable, source, callback, timeout):
    cmd = [
        executable,
        "-nostdin",
        "-v",
        "error",
        "-xerror",
        "-protocol_whitelist",
        "file,pipe",
        "-i",
        str(source),
        "-map",
        "0:V:0",
        "-map",
        "0:a?",
        "-c:v",
        "rawvideo",
        "-fps_mode",
        "passthrough",
        "-c:a",
        "pcm_s32le",
        "-f",
        "streamhash",
        "-hash",
        "sha256",
        "-",
    ]
    with subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL) as proc:
        try:
            callback(proc)
            result = proc.communicate(timeout=timeout)[0]
            require(proc.returncode == 0 and result)
            return result
        finally:
            if proc.poll() is None:
                proc.kill()


def verify_timing(probe, source, output, tracks, callback, timeout):
    """Compare video PTS in presentation order. MKV typically rounds to 1 ms.

    Audio block boundaries can change with FLAC. Check each block against
    the cumulative sample count and retain the offset relative to the video.
    The frame index is on disk so long inputs do not fill process memory.
    """

    def timeline(path, selector):
        cmd = [
            probe,
            "-v",
            "error",
            "-protocol_whitelist",
            "file,pipe",
            "-select_streams",
            selector,
            "-show_frames",
            "-show_entries",
            "frame=best_effort_timestamp_time,nb_samples",
            "-of",
            "compact=p=0:nk=0",
            str(path),
        ]
        with subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL) as proc:
            watchdog = threading.Timer(timeout, proc.kill)
            watchdog.start()
            try:
                callback(proc)
                for line in proc.stdout:
                    values = dict(field.split(b"=", 1) for field in line.strip().split(b"|") if b"=" in field)
                    if b"best_effort_timestamp_time" in values:
                        yield (
                            round(float(values[b"best_effort_timestamp_time"]) * 1000000),
                            int(values.get(b"nb_samples", 0)),
                        )
                require(proc.wait() == 0)
            finally:
                watchdog.cancel()
                if proc.poll() is None:
                    proc.kill()

    with TemporaryFile(dir=output.parent) as index:
        for pts, _ in timeline(source, "V:0"):
            index.write(pts.to_bytes(8, "little", signed=True))
        require(index.tell() > 0)
        index.seek(0)
        for pts, _ in timeline(output, "V:0"):
            previous = index.read(8)
            require(len(previous) == 8 and abs(pts - int.from_bytes(previous, "little", signed=True)) <= 1001)
        require(not index.read(1))
    for i, track in enumerate(tracks):
        counts = []
        for path in (source, output):
            samples = 0
            for pts, count in timeline(path, f"a:{i}"):
                require(count > 0 and track["sample_rate"])
                if samples == 0:
                    start = pts
                require(abs(pts - start - samples * 1000000 / track["sample_rate"]) <= 1001)
                samples += count
            require(samples > 0)
            counts.append((start, samples))
        require(abs(counts[0][0] - counts[1][0]) <= 1001 and counts[0][1] == counts[1][1])


def verify_profile(executable, source: Path, output: Path, profile, plan, callback, timeout):
    probe = engine_path("ffprobe")
    require(probe)
    data = _probe_with_ffprobe(output, probe)
    streams = data["streams"]
    audio = [x for x in streams if x["codec_type"] == "audio"]
    video = [x for x in streams if x["codec_type"] == "video"]
    container = data["format"]["format_name"].split(",")
    require({"adts": "aac"}.get(profile.muxer, profile.muxer) in container)
    if not plan.get("preserve_metadata", True):
        for item in [data["format"], *streams]:
            require(
                not {k.lower() for k in item.get("tags", {})}.intersection(
                    {
                        "title",
                        "artist",
                        "comment",
                        "location",
                        "creation_time",
                        "copyright",
                        "album",
                        "description",
                    }
                )
            )
        require(not data.get("chapters"))
    original = plan.get("source_analysis")
    if not original:
        before = _probe_with_ffprobe(source, probe)
        sound = any(s["codec_type"] == "audio" for s in before["streams"])
        codecs = {"libmp3lame": "mp3", "libopus": "opus", "libx264": "h264", "libvpx-vp9": "vp9"}
        expected = [codecs.get(c, c) for c in profile.required_encoders]
        require(len(video) == int(profile.family == "video"))
        require(len(audio) == int(sound))
        if audio:
            require(audio[0]["codec_name"] == expected[-1])
        if video:
            require(video[0]["codec_name"] == expected[0])
        for key in ("duration",):
            a, b = before["format"].get(key), data["format"].get(key)
            if a and b:
                require(abs(float(a) - float(b)) < max(0.25, float(a) * 0.02))
        report = {
            "validation": "passed",
            "output": {"size_bytes": output.stat().st_size},
            "input": {"size_bytes": source.stat().st_size},
        }
        if video:
            # The converter maps 0:V:0, which excludes attached artwork.
            track = main_video_stream(before["streams"])
            report["input"].update(frame_rates(track))
            report["output"].update(frame_rates(video[0]))
        return report
    result = analyze_video(output, "result." + profile.output_extension, executable)
    require(len(video) == 1)
    vin, vout = original["video"], result["video"]
    a, b = original["duration_seconds"], result["duration_seconds"]
    if a:
        require(b and abs(a - b) <= max(0.1, 2 / (vin.get("fps") or 24)))
    tracks = original["audio"]
    mode = plan["job_type"]
    if mode in ("encoder_remux", "encoder_lossless"):
        require(len(audio) == len(tracks))
        require(
            (vin["width"], vin["height"], vin["rotation"])
            == (vout["width"], vout["height"], vout["rotation"])
        )
        for src, dst in zip(tracks, result["audio"], strict=True):
            require(src["channels"] == dst["channels"] and src["sample_rate"] == dst["sample_rate"])
        if mode == "encoder_remux":
            require(vout["codec"] == vin["codec"])
            require([x["codec"] for x in tracks] == [x["codec"] for x in result["audio"]])
            require(original["subtitles"] == result["subtitles"])
        else:
            require(vout["codec"] == "ffv1" and vin["pixel_format"] == vout["pixel_format"])
            require(all(x["codec_name"] == "flac" for x in audio))
            for key in (
                "color_transfer",
                "color_range",
                "color_space",
                "color_primaries",
                "field_order",
                "sample_aspect_ratio",
            ):
                require(vin.get(key) in (None, "unknown") or vin.get(key) == vout.get(key))
            verify_timing(probe, source, output, tracks, callback, timeout)
            require(
                decoded_hash(executable, source, callback, timeout)
                == decoded_hash(executable, output, callback, timeout)
            )
    else:
        verify_geometry(vout, plan["options"])
        require(len(audio) == int(bool(tracks)) and all(x["codec_name"] == "aac" for x in audio))
    report = build_comparison(original, result, plan)
    if mode == "encoder_lossless":
        report["validation"] = {
            "decoded_video_equal": True,
            "decoded_audio_equal": True if tracks else "not_applicable",
            "timing_verified": True,
        }
        report["verified_lossless"] = True
    return report
