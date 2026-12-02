import ee

from eetools.constants import (
    WDPA_COUNTRY_FIELD,
    WDPA_ID_FIELD,
    WDPA_POLYGONS_COLLECTION,
)
from eetools.io import export_table_to_drive


def get_wdpa_collection(
    country: str | None = None,
    identifier: int | float | None = None,
) -> ee.FeatureCollection:
    """Load WDPA protected-area polygons from UNEP-WCMC and IUCN.
    Attribution is mandatory. Commercial use requires prior written UNEP-WCMC permission.

    Args:
        country: Alpha-3 country code (e.g. 'BWA', 'KEN') matched against ISO3, or None for any country.
        identifier: Protected-area SITE_ID (historically WDPAID), or None for any site.

    Returns:
        Lazy collection matching both supplied filters, or the full global collection when neither is supplied.
    """
    fc = ee.FeatureCollection(WDPA_POLYGONS_COLLECTION)
    if country is not None:
        fc = fc.filter(ee.Filter.eq(WDPA_COUNTRY_FIELD, country))
    if identifier is not None:
        fc = fc.filter(ee.Filter.eq(WDPA_ID_FIELD, identifier))
    return fc


def get_wdpa_in_aoi(aoi: ee.Geometry) -> ee.FeatureCollection:
    """Load the WDPA protected-area polygons intersecting an AOI.

    Args:
        aoi: Area of interest as ee.Geometry; features intersecting it are returned.

    Returns:
        ee.FeatureCollection of WDPA polygons whose geometry intersects the AOI.
    """
    return ee.FeatureCollection(WDPA_POLYGONS_COLLECTION).filterBounds(aoi)


def keep_polygon_geometries(
    collection: ee.FeatureCollection,
) -> ee.FeatureCollection:
    """Keep only polygon parts of each WDPA feature.
    Use for SHP exports (the wrappers offer polygons_only=True). GeoJSON accepts mixed geometries.

    Args:
        collection: Features that may contain mixed geometries, such as polygons and lines.

    Returns:
        Polygon parts with properties preserved. Polygon/MultiPolygon pass through, and features without polygon parts become empty.
    """

    def _to_polygons(feature: ee.Feature) -> ee.Feature:
        feature = ee.Feature(feature)
        # Split into component geometries; keep only the polygon parts and re-union them.
        # The temporary "_gtype" lives only on these throwaway component features, so the
        # returned feature keeps its original properties (just a new geometry).
        polygon_parts = ee.FeatureCollection(
            feature.geometry()
            .geometries()
            .map(
                lambda g: ee.Feature(ee.Geometry(g)).set(
                    "_gtype", ee.Geometry(g).type()
                )
            )
        ).filter(ee.Filter.eq("_gtype", "Polygon"))
        return feature.setGeometry(polygon_parts.geometry())

    return collection.map(_to_polygons)


def export_wdpa_in_aoi_to_drive(
    aoi: ee.Geometry,
    folder: str,
    file_prefix: str,
    file_format: str = "GeoJSON",
    polygons_only: bool = False,
) -> ee.FeatureCollection:
    """Start a Google Drive vector export of WDPA polygons intersecting an AOI.

    Args:
        aoi: Boundary used to filter protected areas.
        folder: Drive folder for the export.
        file_prefix: Filename stem and task description.
        file_format: Vector format, e.g. 'GeoJSON' (default), 'SHP' or 'CSV'.
        polygons_only: Coerce mixed geometries with keep_polygon_geometries() before export.
            Set True for SHP. False by default.

    Returns:
        The AOI-filtered WDPA polygons submitted for export.
    """
    pas = get_wdpa_in_aoi(aoi)
    if polygons_only:
        pas = keep_polygon_geometries(pas)
    export_table_to_drive(
        collection=pas,
        description=file_prefix,
        folder=folder,
        fileNamePrefix=file_prefix,
        fileFormat=file_format,
    )
    return pas


def export_wdpa_to_drive(
    folder: str,
    file_prefix: str,
    country: str | None = None,
    identifier: int | float | None = None,
    file_format: str = "GeoJSON",
    polygons_only: bool = False,
) -> ee.FeatureCollection:
    """Start a Google Drive export of WDPA protected areas by country or site ID.

    Args:
        folder: Drive folder for the export.
        file_prefix: Filename stem and task description.
        country: Alpha-3 country code (e.g. 'BWA'), or None to omit the country filter.
        identifier: Protected-area SITE_ID (historically WDPAID), or None to omit the site filter.
        file_format: Vector format, e.g. 'GeoJSON' (default), 'SHP' or 'CSV'.
        polygons_only: Coerce mixed geometries with keep_polygon_geometries() before export.
            Set True for SHP. False by default.

    Returns:
        The filtered WDPA polygons submitted for export.

    Raises:
        ValueError: If both country and identifier are None (global export).
    """
    if country is None and identifier is None:
        raise ValueError(
            "Provide at least one of country (ISO3) or identifier (WDPAID) to bound the "
            "export; refusing to export the full global WDPA collection."
        )

    pas = get_wdpa_collection(country=country, identifier=identifier)
    if polygons_only:
        pas = keep_polygon_geometries(pas)
    export_table_to_drive(
        collection=pas,
        description=file_prefix,
        folder=folder,
        fileNamePrefix=file_prefix,
        fileFormat=file_format,
    )
    return pas
