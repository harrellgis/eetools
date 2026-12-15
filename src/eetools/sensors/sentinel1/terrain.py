"""Radiometric terrain normalisation for Sentinel-1 GRD (Vollrath et al. 2020)."""

import math

import ee

from eetools.constants import S1_ANGLE_BAND, S1_HEADING_PROPERTY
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


def _sensor_azimuth(image: ee.Image) -> ee.Number:
    """Return the bearing towards the sensor in degrees clockwise from north."""
    heading = ee.Number(image.get(S1_HEADING_PROPERTY))
    return heading.subtract(90).mod(360).add(360).mod(360)


def normalize_terrain(image: ee.Image, elevation: ee.Image | None = None) -> ee.Image:
    """Correct Sentinel-1 backscatter for slope and mask layover and shadow.

    Never mix the gamma0 output with sigma0, or ascending with descending passes. The correction is partial. It is
    unreliable near the layover and shadow limits, which depend on the incidence angle: facing slopes come out too
    low, slopes facing away too high.

    Args:
        image: GRD scene with sigma0 in dB, the ``angle`` band and ``platformHeading``.
        elevation: Elevation in metres, defaulting to Copernicus GLO-30.

    Returns:
        Gamma0 bands in dB with scene properties preserved and missing slopes masked.
    """
    angle = image.select(S1_ANGLE_BAND)
    terrain = get_terrain(elevation=elevation, add_elevation=False)
    correction = _terrain_correction_db(
        angle,
        terrain.select("slope"),
        terrain.select("aspect").unmask(0),  # flat ground has no aspect
        ee.Image.constant(_sensor_azimuth(image)),
    )
    bands = image.bandNames().remove(S1_ANGLE_BAND)
    corrected = image.select(bands).add(correction).toFloat()
    return image.addBands(corrected, None, True).select(bands)
