from unittest.mock import call, patch

import geopandas as gpd
import numpy as np
import pytest
from shapely.geometry import Point, mapping

from eetools import vectors

# --------------------------------------------------------------------------- #
# Feature conversion                                                          #
# --------------------------------------------------------------------------- #


def test_geodataframe_to_features_preserves_properties_and_order() -> None:
    first, last = Point(32, -3), Point(33, -4)
    gdf = gpd.GeoDataFrame(
        {"count": np.array([4, 3, 2, 1]), "score": [np.nan, 1.0, 2.0, 3.0]},
        geometry=[first, None, Point(), last],
        crs="EPSG:4326",
    )
    with patch.object(vectors, "ee") as mock_ee:
        result = vectors.geodataframe_to_features(gdf)

    assert mock_ee.Geometry.call_args_list == [
        call(mapping(point), proj=None, geodesic=None) for point in (first, last)
    ]
    geometry = mock_ee.Geometry.return_value
    assert mock_ee.Feature.call_args_list == [
        call(geometry, {"count": 4, "score": None}),
        call(geometry, {"count": 1, "score": 3.0}),
    ]
    assert type(mock_ee.Feature.call_args_list[0].args[1]["count"]) is int
    mock_ee.FeatureCollection.assert_called_once_with(
        [mock_ee.Feature.return_value] * 2
    )
    assert result is mock_ee.FeatureCollection.return_value


@pytest.mark.parametrize("crs, geodesic", [(None, None), ("EPSG:32736", False)])
def test_geodataframe_to_features_reprojects(
    crs: str | None, geodesic: bool | None
) -> None:
    geographic = (33, 0)
    projected = (500000, 10000000)
    point, source_crs = (geographic, "EPSG:4326") if crs else (projected, "EPSG:32736")
    gdf = gpd.GeoDataFrame(geometry=[Point(*point)], crs=source_crs)
    with patch.object(vectors, "ee") as mock_ee:
        vectors.geodataframe_to_features(gdf, crs=crs, geodesic=geodesic)

    args, kwargs = mock_ee.Geometry.call_args
    expected = projected if crs else geographic
    assert args[0]["coordinates"] == pytest.approx(expected)
    assert kwargs == {"proj": crs, "geodesic": geodesic}


@pytest.mark.parametrize("keep_properties", [True, False])
def test_geodataframe_to_features_keeps_id(keep_properties: bool) -> None:
    gdf = gpd.GeoDataFrame(
        {"site_id": [42], "name": ["site"]}, geometry=[Point(33, 0)], crs="EPSG:4326"
    )
    with patch.object(vectors, "ee") as mock_ee:
        vectors.geodataframe_to_features(
            gdf, id_property="site_id", keep_properties=keep_properties
        )

    expected = {"site_id": 42, "system:index": "42"}
    if keep_properties:
        expected["name"] = "site"
    mock_ee.Feature.assert_called_once_with(mock_ee.Geometry.return_value, expected)


def test_vector_file_to_features_delegates() -> None:
    with (
        patch.object(vectors, "_read_vector_gdf") as read,
        patch.object(vectors, "geodataframe_to_features") as convert,
    ):
        result = vectors.vector_file_to_features("sites.gpkg", "sites", False)

    read.assert_called_once_with("sites.gpkg", layer="sites")
    convert.assert_called_once_with(read.return_value, keep_properties=False)
    assert result is convert.return_value


# --------------------------------------------------------------------------- #
# Input validation                                                            #
# --------------------------------------------------------------------------- #


@pytest.mark.parametrize(
    "geometries, crs, id_property, match",
    [
        ([], "EPSG:4326", None, "no features"),
        ([Point(33, 0)], None, None, "no CRS"),
        ([None, Point()], "EPSG:4326", None, "No valid geometries found"),
        ([Point(33, 0)], "EPSG:4326", "missing", "missing"),
        ([Point(33, 0), None], "EPSG:4326", "site_id", "duplicate"),
    ],
)
def test_geodataframe_to_features_rejects_invalid_input(
    geometries: list[Point | None], crs: str | None, id_property: str | None, match: str
) -> None:
    gdf = gpd.GeoDataFrame(
        {"site_id": [42] * len(geometries)}, geometry=geometries, crs=crs
    )
    with patch.object(vectors, "ee"), pytest.raises(ValueError, match=match):
        vectors.geodataframe_to_features(gdf, id_property=id_property)


def test_geodataframe_to_features_rejects_ids_equal_as_strings() -> None:
    gdf = gpd.GeoDataFrame(
        {"site_id": [42, "42"]}, geometry=[Point(33, 0)] * 2, crs="EPSG:4326"
    )
    with patch.object(vectors, "ee"), pytest.raises(ValueError, match="duplicate"):
        vectors.geodataframe_to_features(gdf, id_property="site_id")
