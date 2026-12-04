import struct
import subprocess
import sys
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pytest
import rasterio
from rasterio.transform import from_origin

from eetools.local import class_areas, frequency_histogram, pixel_area


def test_pixel_area_transform() -> None:
    assert pixel_area(SimpleNamespace(a=30, e=-30)) == 900.0


@pytest.mark.parametrize("path_type", [str, Path])
def test_pixel_area_geotiff(tmp_path: Path, path_type: type[str] | type[Path]) -> None:
    path = tmp_path / "pixels.tif"
    with rasterio.open(
        path,
        "w",
        driver="GTiff",
        width=1,
        height=1,
        count=1,
        dtype="uint8",
        crs="EPSG:32637",
        transform=from_origin(500_000, 100_000, 30, 20),
    ) as dst:
        dst.write(np.ones((1, 1), dtype=np.uint8), 1)

    assert pixel_area(path_type(path)) == 600.0


def test_class_areas_requested_codes() -> None:
    assert class_areas([1, 1, 2], [1.0, 0.5, 1.0], 0.09, [1, 2, 3]) == {
        1: 0.135,
        2: 0.09,
        3: 0.0,
    }


def test_class_areas_counts_sorted_finite_classes() -> None:
    areas = class_areas([[3, 1, 3], [np.nan, np.inf, -np.inf]])
    assert list(areas.items()) == [(1, 1.0), (3, 2.0)]


def test_class_areas_drops_both_masks() -> None:
    classes = np.ma.array([1, 2, 3, 4], mask=[False, True, False, False])
    weights = np.ma.array([0.5, 0.8, 0.3, 1.0], mask=[False, False, True, False])
    assert class_areas(classes, weights) == {1: 0.5, 4: 1.0}


@pytest.mark.parametrize("dtype", [np.float32, np.float64])
def test_class_areas_matches_tgbs_rs_bits(dtype: type[np.floating]) -> None:
    rng = np.random.default_rng(66)
    classes = rng.integers(0, 5, size=(31, 59))
    weights = rng.random(classes.shape).astype(dtype)
    area = 0.09
    codes = range(6)
    actual = class_areas(classes, weights, area, codes)
    for code in codes:
        expected = float(weights[classes == code].sum() * area)
        assert struct.pack("d", actual[code]) == struct.pack("d", expected)


def test_class_areas_rejects_shape_mismatch() -> None:
    with pytest.raises(ValueError, match="shape"):
        class_areas([[1, 2]], [1.0, 1.0])


def test_frequency_histogram_filters_casts_and_sorts() -> None:
    values = np.ma.array([3, 1.9, 3.2, 4, np.nan, np.inf], mask=[0, 0, 0, 1, 0, 0])
    histogram = frequency_histogram(values)
    assert list(histogram.items()) == [(1, 1), (3, 2)]
    assert all(
        type(key) is int and type(count) is int for key, count in histogram.items()
    )


def test_frequency_histogram_keeps_large_unsigned_codes() -> None:
    values = np.array([2**64 - 1, 2**63, 2**64 - 1], dtype=np.uint64)
    assert frequency_histogram(values) == {2**63: 1, 2**64 - 1: 2}


def test_local_numpy_functions_do_not_import_rasterio() -> None:
    subprocess.run(
        [
            sys.executable,
            "-c",
            "import sys\n"
            "import eetools.local as local\n"
            "assert 'rasterio' not in sys.modules\n"
            "assert local.class_areas([1]) == {1: 1.0}\n"
            "assert local.frequency_histogram([1]) == {1: 1}\n"
            "assert 'rasterio' not in sys.modules\n",
        ],
        check=True,
        capture_output=True,
        text=True,
    )
