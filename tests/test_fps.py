"""Source frame rates must survive probing, transport and real encoding."""

import struct
import sys
from fractions import Fraction
from types import SimpleNamespace

import pytest

from batchconv.api import create_app
from batchconv.encoder import (
    _normalize_stream,
    _probe_with_android,
    _probe_with_ffmpeg_text,
    frame_rates,
)
from batchconv.settings import Settings
from scripts.check_fps import CONVERTER, ENCODER, check, make_source


@pytest.mark.parametrize(
    "value,ratio",
    [
        ("28.77", "2877/100"),
        ("28.77123", "2877123/100000"),
        ("60000/2002", "30000/1001"),
        ("24000/1001", "24000/1001"),
        ("0.5", "1/2"),
        (30, "30/1"),
        ("30000:1001", "30000/1001"),
    ],
)
def test_exact_rate(value, ratio):
    v = _normalize_stream({"avg_frame_rate": value, "r_frame_rate": "30/1"})
    assert v["avg_frame_rate"] == ratio and v["r_frame_rate"] == "30/1"
    assert v["avg_fps"] == v["fps"] == float(Fraction(ratio))


@pytest.mark.parametrize("value", ["0/0", "0/1", "-1/1", "2/0", "N/A", "nan", "1e999999", None, {}, []])
def test_invalid_rate(value):
    v = _normalize_stream({"avg_frame_rate": value, "r_frame_rate": "24000/1001"})
    assert v["avg_frame_rate"] is None and v["avg_fps"] is None
    assert v["fps"] == float(Fraction(24000, 1001))
    assert _normalize_stream({"r_frame_rate": value})["fps"] is None


@pytest.mark.parametrize("value,ratio", [(28.77, "2877/100"), (27.7777, "277777/10000"), (24, "24/1")])
def test_android_frame_rate(monkeypatch, tmp_path, value, ratio):
    class Extractor:
        released = False

        def setDataSource(self, path):
            pass

        def getTrackCount(self):
            return 1

        def getTrackFormat(self, index):
            return self

        def containsKey(self, key):
            return key in {"frame-rate", "mime"}

        def getString(self, key):
            return "video/avc"

        def getFloat(self, key):
            if isinstance(value, int):
                raise TypeError
            return struct.unpack("!f", struct.pack("!f", value))[0]

        def getInteger(self, key):
            return int(value)

        def release(self):
            self.released = True

    extractor = Extractor()
    monkeypatch.setitem(sys.modules, "jnius", SimpleNamespace(autoclass=lambda _: lambda: extractor))
    stream = _probe_with_android(tmp_path)["streams"][0]
    assert extractor.released
    assert frame_rates(stream) == {
        "r_frame_rate": ratio,
        "avg_frame_rate": None,
        "frame_rate_estimated": True,
    }


def test_ffmpeg_text_is_an_estimate(monkeypatch, tmp_path):
    output = "Stream #0:0: Video: h264, yuv420p, 640x360, 28.77 fps, 30 tbr"
    monkeypatch.setattr("batchconv.encoder.subprocess.run", lambda *a, **k: SimpleNamespace(stderr=output))
    stream = _probe_with_ffmpeg_text(tmp_path, "ffmpeg")["streams"][0]
    assert frame_rates(stream) == {
        "avg_frame_rate": "2877/100",
        "r_frame_rate": None,
        "frame_rate_estimated": True,
    }


@pytest.fixture(scope="module")
def client(tmp_path_factory):
    app = create_app(Settings(data_dir=tmp_path_factory.mktemp("fps")), api_token="test-only")
    app.config.update(LOCAL_HOST="localhost", LOCAL_ORIGIN="http://localhost")
    try:
        with app.test_client() as c:
            c.environ_base["HTTP_X_APP_TOKEN"] = "test-only"
            yield c
    finally:
        app.extensions["batchconv_manager"].close()


@pytest.mark.parametrize(
    "rate,mode,policy",
    [
        ("2877/100", CONVERTER, "source"),
        ("2877/100", "video_webm_vp9_opus", "source"),
        ("jitter", "video_mp4_mpeg4_aac", "source"),
        ("2877123/100000", "video_mp4_mpeg4_aac", "source"),
        ("2877/100", ENCODER, "source"),
        ("2877123/100000", ENCODER, "source"),
        ("24000/1001", CONVERTER, "source"),
        ("120000/1001", ENCODER, "source"),
        ("1/2", ENCODER, "source"),
        ("jitter", CONVERTER, "source"),
        ("jitter", ENCODER, "source"),
        ("jitter", "encoder_compress_target", "source"),
        ("2877/100", ENCODER, 30),
    ],
)
def test_media_fps(client, tmp_path, rate, mode, policy):
    source = tmp_path / "clip.mp4"
    make_source(source, rate)
    check(client, source, rate, mode, policy)
