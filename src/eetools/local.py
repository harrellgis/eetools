"""Summarize local raster pixels. SMA array helpers arrive with #60."""

from collections.abc import Iterable
from os import PathLike
from typing import Protocol

import numpy as np
from numpy.typing import ArrayLike, NDArray


class _Transform(Protocol):
    @property
    def a(self) -> float: ...

    @property
    def e(self) -> float: ...


def pixel_area(source: _Transform | str | PathLike[str]) -> float:
    """Calculate the area of one raster pixel.

    Args:
        source: Affine transform or path to a raster with metre-based coordinates.

    Returns:
        Pixel area in square metres.
    """
    transform: _Transform
    if isinstance(source, (str, PathLike)):
        import rasterio

        with rasterio.open(source) as dataset:
            transform = dataset.transform
    else:
        transform = source
    return float(abs(transform.a * transform.e))


def class_areas(
    classes: ArrayLike,
    weights: ArrayLike | None = None,
    pixel_area: float = 1.0,
    codes: Iterable[int | float] | None = None,
) -> dict[int, float]:
    """Sum pixel areas by class, dropping cells masked in either input.

    Args:
        classes: Class codes for each pixel.
        weights: Same-shape coverage weights, defaulting to one per pixel.
        pixel_area: Area of a full pixel in the desired output units.
        codes: Codes to report, defaulting to the sorted finite classes present.

    Returns:
        Area per integer class code, including zero for requested absent codes.

    Raises:
        ValueError: Classes and weights have different shapes.
    """
    class_cells: np.ma.MaskedArray = np.ma.asarray(classes)
    weight_cells: np.ma.MaskedArray = np.ma.asarray(
        np.ones(class_cells.shape) if weights is None else weights
    )
    if class_cells.shape != weight_cells.shape:
        raise ValueError("classes and weights must have the same shape")
    valid = ~(np.ma.getmaskarray(class_cells) | np.ma.getmaskarray(weight_cells))
    c_arr, w = np.asarray(class_cells)[valid], np.asarray(weight_cells)[valid]
    if codes is None:
        codes = np.unique(c_arr[np.isfinite(c_arr)])
    return {int(c): float(w[c_arr == c].sum() * pixel_area) for c in codes}


def frequency_histogram(values: ArrayLike) -> dict[int, int]:
    """Count integer-cast pixel values, dropping masked and non-finite cells.

    Args:
        values: Pixel values of any shape.

    Returns:
        Pixel count per integer value, in ascending order.
    """
    cells: NDArray = np.ma.asarray(values).compressed()
    if not np.issubdtype(cells.dtype, np.integer):
        cells = cells[np.isfinite(cells)].astype(int)
    codes, counts = np.unique(cells, return_counts=True)
    return {int(code): int(count) for code, count in zip(codes, counts, strict=True)}
