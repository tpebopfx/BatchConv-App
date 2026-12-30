"""Regression cases for encoder geometry, including real, unaligned 4:4:4 inputs."""

from fractions import Fraction

import pytest

from batchconv.api import create_app
from batchconv.encoder import (
    EncoderError,
    _normalize_stream,
    fit_even_dimensions,
    output_dimensions,
    resolution_choices,
)
from batchconv.settings import Settings
from scripts.check_geometry import inspect_clip


@pytest.fixture(scope="module")
def geometry_client(tmp_path_factory):
    app = create_app(Settings(data_dir=tmp_path_factory.mktemp("geometry")), api_token="test-only")
    app.config.update(LOCAL_HOST="localhost", LOCAL_ORIGIN="http://localhost")
    try:
        with app.test_client() as client:
            client.environ_base["HTTP_X_APP_TOKEN"] = "test-only"
            yield client
    finally:
        app.extensions["batchconv_manager"].close()


@pytest.mark.parametrize(
    "w,h,preset,expected",
    [
        (1306, 734, "source", (1306, 734)),
        (1306, 734, "720p", (1280, 720)),
        (1280, 734, "720p", (1256, 720)),
        (1366, 734, "720p", (1280, 688)),
        (734, 734, "720p", (720, 720)),
        (1279, 719, "1080p", (1278, 718)),
        (1367, 767, "1080p", (1366, 766)),
        (735, 1299, "1080p", (734, 1298)),
        (853, 479, "720p", (852, 478)),
        (710, 181, "360p", (636, 162)),
        (1920, 3, "source", (1280, 2)),
        (3196, 5, "720p", (1278, 2)),
        (3, 3, "1080p", (2, 2)),
    ],
)
def test_rounding_bounds_and_transposition(w, h, preset, expected):
    assert output_dimensions(preset, w, h) == expected
    assert output_dimensions(preset, h, w) == expected[::-1]
    sizes = resolution_choices({"video": {"width": w, "height": h}})
    assert expected in sizes.values()
    prev = (w, h)
    for a, b in sizes.values():
        assert a % 2 == b % 2 == 0 and 2 <= a <= prev[0] and 2 <= b <= prev[1]
        prev = (a, b)


@pytest.mark.parametrize(
    "params",
    [
        (1, 734, 1920, 1080),
        (734, 1, 1080, 1920),
        (50, 40, 1, 100),
        (50, 40, 100, 1),
        (4096, 2, 1920, 1080),
        (2, 4096, 1080, 1920),
    ],
)
def test_infeasible_frames_are_rejected(params):
    with pytest.raises(EncoderError, match="invalid_dimensions"):
        fit_even_dimensions(*params)
    if min(params[:2]) == 2:
        w, h = params[:2]
        assert resolution_choices({"video": {"width": w, "height": h}}) == {"source": (w, h)}


def test_non_square_pixels_use_true_dar_after_rotation():
    stream = _normalize_stream(
        dict(width=1441, height=1081, sample_aspect_ratio="4:3", side_data_list=[dict(rotation=-90)])
    )
    sizes = resolution_choices({"video": stream})
    # Rounding display dimensions before computing DAR produces 480 x 852 instead.
    assert sizes["480p"] == (480, 854)
    dar = Fraction(1081 * 3, 1441 * 4)
    for w, h in sizes.values():
        assert abs(Fraction(w, h) / dar - 1) <= Fraction(1, 200)


@pytest.mark.parametrize(
    "w,h,preset,outcome",
    [
        (1306, 734, "720p", "encoded"),
        (1367, 767, "1080p", "encoded"),
        (735, 1299, "1080p", "encoded"),
        (1920, 3, "source", "encoded"),
        (4096, 2, "1080p", "rejected_preset"),
        (1, 734, "source", "rejected_input"),
        (734, 1, "source", "rejected_input"),
    ],
)
def test_real_geometry(tmp_path, geometry_client, w, h, preset, outcome):
    row = inspect_clip(geometry_client, tmp_path, w, h, preset)
    assert row["outcome"] == outcome
