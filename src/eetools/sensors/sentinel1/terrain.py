"""Radiometric terrain normalisation for Sentinel-1 GRD (Vollrath et al. 2020)."""

import math

import ee

from eetools.constants import S1_ANGLE_BAND
from eetools.sensors.dem.preprocessing import get_terrain
from eetools.utils import linear_to_db


def _terrain_correction_db(
    theta: ee.Image, slope: ee.Image, aspect: ee.Image, sensor_azimuth: ee.Image
) -> ee.Image:
    """Volume-scattering correction in dB from angles in degrees, masked in layover and shadow."""
    to_rad = math.pi / 180
    theta_rad = theta.multiply(to_rad)
    # Slope steepness towards the sensor: positive when facing it.
    range_slope = (
        slope.multiply(to_rad)
        .tan()
        .multiply(sensor_azimuth.subtract(aspect).multiply(to_rad).cos())
        .atan()
    )
    elevation_angle = theta_rad.multiply(-1).add(math.pi / 2)
    ratio = elevation_angle.tan().divide(elevation_angle.add(range_slope).tan())
    # The tolerance masks pixels exactly on a limit, which rounding can let through.
    visible = range_slope.lt(theta_rad.subtract(1e-6)).And(
        range_slope.gt(elevation_angle.multiply(-1).add(1e-6))
    )
    return linear_to_db(ratio.divide(theta_rad.cos()).updateMask(visible))


def normalize_terrain(image: ee.Image) -> ee.Image:
    """Correct Sentinel-1 backscatter for slope and mask layover and shadow.

    Never mix the gamma0 output with sigma0, or ascending with descending passes. The correction is partial. It is
    unreliable near the layover and shadow limits, which depend on the incidence angle: facing slopes come out too
    low, slopes facing away too high.

    Args:
        image: Sentinel-1 GRD scene with sigma0 bands in dB, the ``angle`` band and its original footprint.

    Returns:
        The backscatter bands as gamma0 in dB, without ``angle``; image properties are kept.
    """
    angle = image.select(S1_ANGLE_BAND)
    # The incidence angle falls towards the sensor, so its aspect points there.
    azimuth = (
        ee.Terrain.aspect(angle)
        .reduceRegion(reducer=ee.Reducer.mean(), geometry=angle.geometry(), scale=1000)
        .getNumber("aspect")
    )
    terrain = get_terrain(add_elevation=False)
    correction = _terrain_correction_db(
        angle,
        terrain.select("slope"),
        terrain.select("aspect").unmask(0),  # flat ground has no aspect
        ee.Image.constant(azimuth),
    )
    bands = image.bandNames().remove(S1_ANGLE_BAND)
    corrected = image.select(bands).add(correction).toFloat()
    return image.addBands(corrected, None, True).select(bands)
