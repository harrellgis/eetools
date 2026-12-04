import fnmatch
import functools
import hashlib
import json
import logging
import math
import re
import warnings
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Literal, cast

import ee
from google.cloud import storage

from eetools._config import get_project
from eetools.constants import (
    DEFAULT_MAX_PIXELS,
    EE_DESCRIPTION_ALLOWED_CHARS,
    EE_DESCRIPTION_MAX_LENGTH,
    EE_TASK_DEAD_STATES,
    EE_TASK_SUCCEEDED_STATE,
    GCS_EXPORT_DTYPES,
    GCS_EXPORT_MAX_PIXELS,
    GCS_EXPORT_NODATA,
    GCS_FIRST_SHARD_SUFFIX,
    GCS_PREFIX_ALLOWED_CHARS,
    GCS_TABLE_FORMATS,
    GRID_REGION_INSET_PX,
    GRID_SNAP_TOLERANCE_PX,
    MANIFEST_RESERVED_BAND_KEYS,
    MANIFEST_VERSION,
    SITE_EXPORT_DTYPE_BYTES,
    SITE_EXPORT_DTYPES,
    SITE_EXPORT_NAME_PATTERN,
    SITE_EXPORT_SCALE_FACTOR,
    SITE_EXPORT_UNSCALED_BANDS,
    SITE_EXPORT_WARN_BYTES,
)

logger = logging.getLogger(__name__)

# Required and optional shapefile sidecar extensions, keyed off the .shp basename.
_SHAPEFILE_REQUIRED_SIDECARS = (".shx", ".dbf")
_SHAPEFILE_OPTIONAL_SIDECARS = (".prj", ".cpg", ".sbn", ".sbx")


def export_image_to_drive(
    image: ee.Image,
    aoi: ee.Geometry,
    description: str,
    folder: str,
    file_prefix: str,
    scale: float,
    crs: str = "EPSG:4326",
):
    """Export a single Earth Engine image to Google Drive, unmasking nodata to -9999.

    Args:
        image: ee.Image to export.
        aoi: Export region as ee.Geometry.
        description: Human-readable task description shown in the EE task manager.
        folder: Google Drive folder name to write the file into.
        file_prefix: Filename prefix (without extension) for the exported GeoTIFF.
        scale: Output pixel size in metres.
        crs: Coordinate reference system for the export (default EPSG:4326).

    Returns:
        ee.batch.Task. Starts the export task and returns the running task object.
    """
    no_data_value = GCS_EXPORT_NODATA["float32"]
    image = image.unmask(no_data_value, sameFootprint=False)

    task = ee.batch.Export.image.toDrive(
        image=image,
        description=description,
        folder=folder,
        fileNamePrefix=file_prefix,
        region=aoi,
        scale=scale,
        crs=crs,
        maxPixels=int(DEFAULT_MAX_PIXELS),
        formatOptions={"noData": no_data_value},
    )

    task.start()
    return task


def export_image_list_to_drive(
    images: list[tuple[ee.Image, str, float]],
    aoi: ee.Geometry,
    folder: str,
    crs: str = "EPSG:4326",
) -> list:
    """Export individually named images to Google Drive via ``export_image_to_drive``.

    Args:
        images: (image, export_name, scale) tuples with pixel sizes in metres.
            Each name serves as both the task description and the file prefix.
        aoi: Export region shared by all images.
        folder: Destination Google Drive folder.
        crs: Shared output CRS (default EPSG:4326).

    Returns:
        One started task per image, in input order.
    """
    tasks = []
    for image, export_name, scale in images:
        task = export_image_to_drive(
            image=image,
            aoi=aoi,
            description=export_name,
            folder=folder,
            file_prefix=export_name,
            scale=scale,
            crs=crs,
        )
        tasks.append(task)

    return tasks


def _image_export_suffix(
    image: ee.Image,
    index: int,
    date_property: str | None = "date",
    fallback_property: str = "year",
) -> str:
    props_to_get = (
        [fallback_property]
        if date_property is None
        else [date_property, fallback_property]
    )
    props = cast(dict, image.toDictionary(props_to_get).getInfo())
    if date_property is not None and props.get(date_property) is not None:
        return str(props[date_property]).replace(":", "-")
    if props.get(fallback_property) is not None:
        return str(props[fallback_property])
    return f"{index:03d}"


def export_image_collection_to_drive(
    collection: ee.ImageCollection,
    aoi: ee.Geometry,
    folder: str,
    file_prefix: str,
    scale: int,
    crs: str = "EPSG:4326",
    band_names: list[str] | None = None,
    sort_property: str = "system:time_start",
    description_prefix: str | None = None,
    date_property: str | None = None,
    fallback_property: str = "year",
    file_suffix: str | None = None,
) -> list:
    """Export every image in an ImageCollection to Google Drive as individual GeoTIFF
    tasks.

    Args:
        collection: ee.ImageCollection to export.
        aoi: Export region as ee.Geometry.
        folder: Google Drive folder name to write files into.
        file_prefix: Base filename prefix shared by all exported images.
        scale: Output pixel size in metres.
        crs: Coordinate reference system for the export (default EPSG:4326).
        band_names: Optional list of band names to select before exporting; all bands used if None.
        sort_property: Image property used to sort the collection before export (default system:time_start).
        description_prefix: Task description prefix; falls back to file_prefix if None.
        date_property: Image property used to build per-image filename suffixes; skipped if None.
        fallback_property: Property used when date_property is absent or None (default year).
        file_suffix: Optional string appended after the per-image suffix in the filename.

    Returns:
        list of ee.batch.Task objects, one per image, all started.
    """
    collection = ee.ImageCollection(collection).sort(sort_property)
    if band_names is not None:
        collection = collection.select(band_names)

    n = cast(int, collection.size().getInfo())
    images = collection.toList(n)
    tasks = []

    for i in range(n):
        image = ee.Image(images.get(i))

        suffix = _image_export_suffix(image, i, date_property, fallback_property)

        description = f"{description_prefix or file_prefix}_{suffix}"
        prefix = (
            f"{file_prefix}_{suffix}"
            if file_suffix is None
            else f"{file_prefix}_{suffix}_{file_suffix}"
        )

        task = export_image_to_drive(
            image=image,
            aoi=aoi,
            description=description,
            folder=folder,
            file_prefix=prefix,
            scale=scale,
            crs=crs,
        )
        tasks.append(task)

    return tasks


def export_site_collections_to_drive(
    site_collections: dict[str, dict],
    folder: str,
    scale: int,
    crs: str = "EPSG:4326",
    band_names: list[str] | None = None,
    sort_property: str = "system:time_start",
    date_property: str = "date",
    fallback_property: str = "year",
    file_suffix: str | None = None,
) -> dict[str, list]:
    """Export one ImageCollection per site from a site dictionary to Google Drive.

    Args:
        site_collections: Dict mapping site_id strings to dicts with keys 'collection' (ee.ImageCollection) and 'aoi' (ee.Geometry).
        folder: Google Drive folder name to write all files into.
        scale: Output pixel size in metres.
        crs: Coordinate reference system for the export (default EPSG:4326).
        band_names: Optional list of band names to select before exporting; all bands used if None.
        sort_property: Image property used to sort each collection before export.
        date_property: Image property used to build per-image filename suffixes.
        fallback_property: Property used when date_property is absent (default year).
        file_suffix: Optional string appended after the per-image suffix in each filename.

    Returns:
        dict mapping each site_id to its list of started ee.batch.Task objects.
    """
    tasks_by_site = {}

    for site_id, site_info in site_collections.items():
        tasks_by_site[site_id] = export_image_collection_to_drive(
            collection=site_info["collection"],
            aoi=site_info["aoi"],
            folder=folder,
            file_prefix=site_id,
            scale=scale,
            crs=crs,
            band_names=band_names,
            sort_property=sort_property,
            description_prefix=(
                site_id if file_suffix is None else f"{site_id}_{file_suffix}"
            ),
            date_property=date_property,
            fallback_property=fallback_property,
            file_suffix=file_suffix,
        )

    return tasks_by_site


def export_image_to_asset(
    image: ee.Image,
    aoi: ee.Geometry,
    asset_id: str,
    description: str,
    scale: int = 10,
    crs: str | None = None,
    project_id: str | None = None,
) -> None:
    """Export an image to a Google Earth Engine asset folder.

    Args:
        image: ee.Image to export.
        aoi: Export region as ee.Geometry.
        asset_id: Full EE asset path for the output (e.g. projects/my-project/assets/foo).
        description: Human-readable task description shown in the EE task manager.
        scale: Output pixel size in metres (default 10).
        crs: Optional coordinate reference system; EE uses the image's native CRS if None.
        project_id: Unused, kept for compatibility.

    Returns:
        None. Starts an EE batch asset-export task and prints the initial task status.
    """
    task = ee.batch.Export.image.toAsset(
        image=image,
        description=description,
        assetId=asset_id,
        region=aoi,
        scale=scale,
        maxPixels=int(DEFAULT_MAX_PIXELS),
        crs=crs,
    )
    task.start()
    logger.info("Export started: %s", task.status())


def export_table_to_drive(
    collection: ee.FeatureCollection,
    description: str,
    folder: str,
    fileNamePrefix: str,
    fileFormat: str = "CSV",
) -> None:
    """Export an Earth Engine FeatureCollection to Google Drive as a tabular file.

    Args:
        collection: ee.FeatureCollection to export.
        description: Human-readable task description shown in the EE task manager.
        folder: Google Drive folder name to write the file into.
        fileNamePrefix: Filename prefix (without extension) for the exported file.
        fileFormat: Output file format, e.g. 'CSV', 'GeoJSON', 'SHP' (default CSV).

    Returns:
        None. Starts an EE batch table-export task and prints the initial task status.
    """
    task = ee.batch.Export.table.toDrive(
        collection=collection,
        description=description,
        folder=folder,
        fileNamePrefix=fileNamePrefix,
        fileFormat=fileFormat,
    )
    task.start()
    logger.info("Export started: %s", task.status())


def check_ee_task_status(task_id: str) -> dict | None:
    """Query an Earth Engine batch task by ID and log its current status fields.

    Args:
        task_id: The EE task ID string to look up.

    Returns:
        dict containing the task status fields (state, description, progress, error_message), or None if the task ID is not found.
    """
    tasks = ee.batch.Task.list()

    for task in tasks:
        if task.id == task_id:
            status = task.status()
            logger.info(
                "Task %s — state=%s, description=%s, progress=%s, error=%s",
                task_id,
                status.get("state"),
                status.get("description"),
                status.get("progress", "N/A"),
                status.get("error_message", "None"),
            )
            return status

    logger.warning("Task ID not found: %s", task_id)
    return None


@functools.cache
def _gcs_client(project_id: str | None) -> Any:
    """Build a Cloud Storage client on EE's own persistent credentials."""
    return storage.Client(
        project=project_id, credentials=ee.data.get_persistent_credentials()
    )


def _upload_file_to_gcs(
    local_path: Path, bucket: str, blob_name: str, project_id: str | None
) -> str:
    """Upload to a GCS object with EE credentials and return its gs:// URI, using the credential project if unspecified."""
    client = _gcs_client(project_id)
    client.bucket(bucket).blob(blob_name).upload_from_filename(str(local_path))
    return f"gs://{bucket}/{blob_name}"


def upload_geotiff_to_asset(
    local_path: str,
    asset_id: str,
    bucket: str,
    gcs_folder: str = "eetools_uploads",
    project_id: str | None = None,
    overwrite: bool = False,
) -> dict:
    """Upload a local GeoTIFF and start ingesting it as an Earth Engine image asset.

    The file is staged in Cloud Storage using EE's persistent credentials (no separate GCS login), then submitted via ``ee.data.startIngestion``.

    Args:
        local_path: Source .tif or .tiff file.
        asset_id: Full output asset path, e.g. projects/my-project/assets/foo.
        bucket: Existing staging bucket writable by the EE-authorized account.
        gcs_folder: Object prefix for staging the file.
        project_id: GEE/GCS project override; defaults to the globally configured project.
        overwrite: Allow ingestion to replace an existing asset at that path.

    Returns:
        Started ingestion task info with the EE task ID under ``id``.

    Raises:
        ValueError: If the local file extension is neither .tif nor .tiff.
    """
    path = Path(local_path)
    if path.suffix.lower() not in (".tif", ".tiff"):
        raise ValueError(f"Expected a .tif/.tiff file, got: {local_path}")

    if project_id is None:
        project_id = get_project()

    gcs_uri = _upload_file_to_gcs(
        path,
        bucket=bucket,
        blob_name=f"{gcs_folder}/{path.name}",
        project_id=project_id,
    )

    request_id = ee.data.newTaskId()[0]
    manifest = {"name": asset_id, "tilesets": [{"sources": [{"uris": [gcs_uri]}]}]}
    result = ee.data.startIngestion(request_id, manifest, allow_overwrite=overwrite)
    logger.info("Image ingestion started: %s", result)
    return result


def upload_shapefile_to_asset(
    local_path: str,
    asset_id: str,
    bucket: str,
    gcs_folder: str = "eetools_uploads",
    project_id: str | None = None,
    overwrite: bool = False,
) -> dict:
    """Upload a local shapefile and start ingesting it as an Earth Engine table asset.

    Stage the files together using EE's persistent credentials (no separate GCS login). Pass only the staged
    .shp URI to ``ee.data.startTableIngestion``, which resolves sibling sidecars.

    Args:
        local_path: Source .shp; uploads sibling .shx and .dbf plus any .prj, .cpg, .sbn or .sbx with the same basename.
        asset_id: Full output asset path, e.g. projects/my-project/assets/foo.
        bucket: Existing staging bucket writable by the EE-authorized account.
        gcs_folder: Object prefix for staging the files.
        project_id: GEE/GCS project override; defaults to the globally configured project.
        overwrite: Allow ingestion to replace an existing asset at that path.

    Returns:
        Started ingestion task info with the EE task ID under ``id``.

    Raises:
        ValueError: If the source lacks a .shp extension or a sibling .shx or .dbf is missing.
    """
    path = Path(local_path)
    if path.suffix.lower() != ".shp":
        raise ValueError(f"Expected a .shp file, got: {local_path}")

    missing = [
        ext
        for ext in _SHAPEFILE_REQUIRED_SIDECARS
        if not path.with_suffix(ext).exists()
    ]
    if missing:
        raise ValueError(
            f"Missing required shapefile sidecar file(s) {missing} next to {local_path}"
        )

    sidecar_paths = [
        sidecar_path
        for ext in _SHAPEFILE_REQUIRED_SIDECARS + _SHAPEFILE_OPTIONAL_SIDECARS
        if (sidecar_path := path.with_suffix(ext)).exists()
    ]

    if project_id is None:
        project_id = get_project()

    gcs_shp_uri = _upload_file_to_gcs(
        path,
        bucket=bucket,
        blob_name=f"{gcs_folder}/{path.name}",
        project_id=project_id,
    )
    for sidecar_path in sidecar_paths:
        _upload_file_to_gcs(
            sidecar_path,
            bucket=bucket,
            blob_name=f"{gcs_folder}/{sidecar_path.name}",
            project_id=project_id,
        )

    request_id = ee.data.newTaskId()[0]
    manifest = {"name": asset_id, "sources": [{"uris": [gcs_shp_uri]}]}
    result = ee.data.startTableIngestion(
        request_id, manifest, allow_overwrite=overwrite
    )
    logger.info("Table ingestion started: %s", result)
    return result


# --------------------------------------------------------------------------- #
# Cloud Storage exports                                                        #
# --------------------------------------------------------------------------- #
# EE batch exports write to the bucket with the credentials of the account that
# authenticated `ee`. That account needs storage.objects.create on the bucket (a
# project owner has it; a service account needs roles/storage.objectAdmin).

_DESCRIPTION_DISALLOWED = re.compile(f"[^{EE_DESCRIPTION_ALLOWED_CHARS}]")
_PREFIX_DISALLOWED = re.compile(f"[^{GCS_PREFIX_ALLOWED_CHARS}]")


def sanitize_file_name_prefix(prefix: str) -> str:
    """Make a Cloud Storage object prefix safe and deterministic.

    Characters outside ``A-Za-z0-9._-/`` become ``_`` and repeated or
    leading/trailing slashes are removed. EE appends the extension itself.

    Args:
        prefix: Raw object prefix, e.g. ``"proj/ndvi/site 01_ndvi"``.

    Returns:
        str. The sanitised prefix, e.g. ``"proj/ndvi/site_01_ndvi"``.

    Raises:
        ValueError: If nothing usable is left after sanitising.
    """
    cleaned = _PREFIX_DISALLOWED.sub("_", prefix)
    cleaned = re.sub(r"/+", "/", cleaned).strip("/")
    if not cleaned:
        raise ValueError(f"file_name_prefix {prefix!r} is empty after sanitising.")
    return cleaned


def sanitize_task_description(description: str) -> str:
    """Make an EE batch task description valid and deterministic.

    Replace characters outside ``A-Za-z0-9.,:;_-`` (including slash) with underscores.
    Truncate overlong results and append an underscore and eight SHA-1 hex digits.

    Args:
        description: Raw description, typically the object prefix.

    Returns:
        A valid description of at most 100 characters.
    """
    cleaned = _DESCRIPTION_DISALLOWED.sub("_", description).strip("_") or "export"
    if len(cleaned) <= EE_DESCRIPTION_MAX_LENGTH:
        return cleaned
    digest = hashlib.sha1(cleaned.encode("utf-8")).hexdigest()[:8]
    return f"{cleaned[: EE_DESCRIPTION_MAX_LENGTH - 9]}_{digest}"


def snapped_transform(
    region: ee.Geometry, crs: str, scale: float, max_error: float = 1
) -> list[float]:
    """Return a north-up affine transform anchored to a shared pixel grid.

    Round the top-left bounds corner outward: floor xmin and ceil ymax to multiples of scale.
    Call only from client-side code because fetching the bounds makes one ``getInfo()`` call.

    Args:
        region: Export region; only its bounds in the target CRS are used.
        crs: Target CRS code, e.g. ``"EPSG:32737"``.
        scale: Positive pixel size in CRS units (metres for UTM).
        max_error: Error margin in CRS units when reprojecting the bounds.

    Returns:
        ``[scale, 0, x0, 0, -scale, y0]``, suitable for ``crs_transform``.

    Raises:
        ValueError: If ``scale`` is not positive.
    """
    if scale <= 0:
        raise ValueError(f"scale must be > 0, got {scale}.")
    coords = ee.Geometry(region).bounds(max_error, ee.Projection(crs)).coordinates()
    ring = cast(list, coords.getInfo())[0]  # bounds() is one non-empty ring
    return _transform_from_ring(ring, scale)


def _transform_from_ring(ring: list[list[float]], scale: float) -> list[float]:
    # Snap outward, but treat edges within GRID_SNAP_TOLERANCE_PX of a grid line as
    # on it (floating-point noise from a round trip through EPSG:4326).
    tol = GRID_SNAP_TOLERANCE_PX
    xs = [pt[0] for pt in ring]
    ys = [pt[1] for pt in ring]
    x0 = round(math.floor(min(xs) / scale + tol) * scale, 10)
    y0 = round(math.ceil(max(ys) / scale - tol) * scale, 10)
    return [float(scale), 0.0, float(x0), 0.0, -float(scale), float(y0)]


def _grid_shape(ring: list[list[float]], transform: list[float]) -> tuple[int, int]:
    """(width, height) in pixels of the snapped grid covering ``ring``."""
    sx, _, x0, _, sy, y0 = transform
    tol = GRID_SNAP_TOLERANCE_PX
    width = math.ceil((max(pt[0] for pt in ring) - x0) / sx - tol)
    height = math.ceil((y0 - min(pt[1] for pt in ring)) / -sy - tol)
    return max(width, 1), max(height, 1)


def _grid_region(
    transform: list[float], shape: tuple[int, int], crs: str
) -> ee.Geometry:
    """Planar rectangle in ``crs`` covering exactly the snapped grid's pixels.

    Inset by a fraction of a pixel, so the export covers exactly ``shape`` pixels
    starting at the transform origin, whatever EE does with edge slivers.
    """
    scale, x0, y0 = transform[0], transform[2], transform[5]
    width, height = shape
    inset = GRID_REGION_INSET_PX * scale
    coords = [
        x0 + inset,
        y0 - height * scale + inset,
        x0 + width * scale - inset,
        y0 - inset,
    ]
    return ee.Geometry.Rectangle(coords, crs, False)


def gcs_object_exists(bucket: str, name: str, project_id: str | None = None) -> bool:
    """Check whether an object exists in a Cloud Storage bucket.

    Uses EE's persistent credentials (the same account the exports write with).

    Args:
        bucket: Bucket name, without ``gs://``.
        name: Full object name within the bucket, e.g. ``"proj/ndvi/s01_ndvi.tif"``.
        project_id: GCP project for the client; falls back to the configured project.

    Returns:
        bool. True if the object exists.
    """
    if project_id is None:
        project_id = get_project()
    client = _gcs_client(project_id)
    return bool(client.bucket(bucket).blob(name).exists())


def _resolve_nodata(dtype: str, nodata: float | None) -> float:
    if dtype not in GCS_EXPORT_DTYPES:
        raise ValueError(f"dtype must be one of {GCS_EXPORT_DTYPES}, got {dtype!r}.")
    return GCS_EXPORT_NODATA[dtype] if nodata is None else nodata


def _cast_image(image: ee.Image, dtype: str) -> ee.Image:
    if dtype == "int16":
        return image.toInt16()
    if dtype == "uint8":
        return image.toUint8()
    if dtype == "uint16":
        return image.toUint16()
    return image.toFloat()


def export_image_to_gcs(
    image: ee.Image,
    region: ee.Geometry,
    *,
    bucket: str,
    file_name_prefix: str,
    description: str | None = None,
    scale: float | None = None,
    crs: str = "EPSG:4326",
    crs_transform: list[float] | None = None,
    dtype: Literal["int16", "uint8", "uint16", "float32"] = "float32",
    nodata: float | None = None,
    cloud_optimized: bool = True,
    max_pixels: float = GCS_EXPORT_MAX_PIXELS,
    skip_existing: bool = True,
    start: bool = True,
) -> ee.batch.Task | None:
    """Export an image to Cloud Storage as a GeoTIFF.

    Small exports write ``<prefix>.tif``; large exports use ``<prefix>-<row>-<col>.tif``
    with ten-digit pixel offsets. Reassemble shards when downloading.

    Args:
        image: Pixels to export without rescaling; pre-scale reflectance or indices for int16, or use ``export_composites_per_site``.
        region: Export region.
        bucket: Required bucket name without ``gs://``; the EE-authenticated account needs ``storage.objects.create``
            (e.g. via ``roles/storage.objectAdmin`` for a service account).
        file_name_prefix: Object prefix without extension, e.g. ``"proj/ndvi/s01_ndvi"``; sanitized.
        description: Sanitized EE task description (at most 100 characters); defaults to the prefix.
        scale: Pixel size in CRS units; pass exactly one of this and ``crs_transform``.
        crs: Output CRS (default EPSG:4326).
        crs_transform: Affine ``[xScale, 0, x0, 0, -yScale, y0]``; use ``snapped_transform`` for a fixed project grid.
        dtype: Stored pixel type: ``"int16"``, ``"uint8"``, ``"uint16"`` or ``"float32"``; cast after filling masked pixels.
        nodata: Fill for masked pixels, including outside the clipped footprint within the export bounds.
            Defaults to -32768 (int16), 0 (uint8), 65535 (uint16) or -9999 (float32).
        cloud_optimized: Write a cloud-optimized GeoTIFF (default True).
        max_pixels: EE export pixel cap (default 1e10).
        skip_existing: Skip if the tif or first shard (``<prefix>-0000000000-0000000000.tif``) exists; requires google-cloud-storage.
        start: Start the task (default True); False leaves it unstarted.

    Returns:
        The export task, or None when skipped.

    Raises:
        ValueError: If both or neither grid options are given, the affine is not six numbers, or the dtype is unknown.
    """
    if (scale is None) == (crs_transform is None):
        raise ValueError("Pass exactly one of scale or crs_transform.")
    if crs_transform is not None and len(crs_transform) != 6:
        raise ValueError(
            f"crs_transform must have 6 elements, got {len(crs_transform)}."
        )
    fill = _resolve_nodata(dtype, nodata)
    prefix = sanitize_file_name_prefix(file_name_prefix)
    task_description = sanitize_task_description(description or prefix)

    if skip_existing:
        candidates = (f"{prefix}.tif", f"{prefix}{GCS_FIRST_SHARD_SUFFIX}.tif")
        existing = next((n for n in candidates if gcs_object_exists(bucket, n)), None)
        if existing is not None:
            logger.info("Skipping export: gs://%s/%s exists", bucket, existing)
            return None

    out = _cast_image(ee.Image(image).unmask(fill, sameFootprint=False), dtype)
    grid: dict[str, Any] = (
        {"scale": scale}
        if crs_transform is None
        else {"crsTransform": [float(v) for v in crs_transform]}
    )

    task = ee.batch.Export.image.toCloudStorage(
        image=out,
        description=task_description,
        bucket=bucket,
        fileNamePrefix=prefix,
        region=region,
        crs=crs,
        maxPixels=int(max_pixels),
        fileFormat="GeoTIFF",
        formatOptions={"cloudOptimized": cloud_optimized, "noData": fill},
        **grid,
    )
    if start:
        task.start()
        logger.info("Export started: gs://%s/%s.tif", bucket, prefix)
    return task


def fetch_pixels(
    image: ee.Image,
    region: ee.Geometry,
    *,
    scale: float | None = None,
    crs: str = "EPSG:4326",
    crs_transform: list[float] | None = None,
    bands: list[str] | None = None,
    dtype: Literal["int16", "uint8", "uint16", "float32"] = "float32",
    nodata: float | None = None,
    file_format: Literal["NUMPY_NDARRAY", "GEO_TIFF"] = "NUMPY_NDARRAY",
) -> Any:
    """Fetch pixels synchronously for a small region.

    Client-side only (one ``getInfo()`` for the bounds); computePixels caps a request at ~48 MB and 32768 px a side.

    Args:
        image: Source image.
        region: Geometry to clip to and cover with the output grid.
        scale: Positive pixel size in CRS units; pass exactly one of scale and crs_transform.
        crs: Output CRS code.
        crs_transform: North-up affine defining the lattice to snap the grid to.
        bands: Ordered bands to fetch; None fetches all bands.
        dtype: Pixel type to cast to after filling masked pixels.
        nodata: Fill for masked pixels and pixels outside the region; defaults as in ``export_image_to_gcs``.
        file_format: Structured NumPy array or GeoTIFF encoding.

    Returns:
        A structured array of shape (height, width) with one field per band, or GeoTIFF bytes.

    Raises:
        ValueError: If the grid parameters, dtype, or file format are invalid.
    """
    if (scale is None) == (crs_transform is None):
        raise ValueError("Pass exactly one of scale or crs_transform.")
    if scale is not None and scale <= 0:
        raise ValueError(f"scale must be > 0, got {scale}.")
    if crs_transform is not None:
        if len(crs_transform) != 6:
            raise ValueError(
                f"crs_transform must have 6 elements, got {len(crs_transform)}."
            )
        sx, shear_x, tx, shear_y, sy, ty = crs_transform
        if shear_x or shear_y or sx <= 0 or sy >= 0:
            raise ValueError("crs_transform must be north-up.")
    fill = _resolve_nodata(dtype, nodata)
    if file_format not in ("NUMPY_NDARRAY", "GEO_TIFF"):
        raise ValueError(f"Unknown file_format: {file_format!r}.")

    coords = ee.Geometry(region).bounds(1, ee.Projection(crs)).coordinates()
    ring = cast(list[list[list[float]]], coords.getInfo())[0]  # bounds() is one ring
    if scale is not None:
        transform = _transform_from_ring(ring, scale)
    else:
        # Whole-pixel offsets from the supplied origin keep the grid on its lattice.
        tol = GRID_SNAP_TOLERANCE_PX
        col = math.floor((min(pt[0] for pt in ring) - tx) / sx + tol)
        row = math.floor((max(pt[1] for pt in ring) - ty) / sy + tol)
        transform = [sx, 0.0, tx + col * sx, 0.0, sy, ty + row * sy]
    width, height = _grid_shape(ring, transform)
    affine_keys = ("scaleX", "shearX", "translateX", "shearY", "scaleY", "translateY")
    out = _cast_image(
        ee.Image(image).clip(region).unmask(fill, sameFootprint=False), dtype
    )
    request: dict[str, Any] = {
        "expression": out,
        "fileFormat": file_format,
        "grid": {
            "crsCode": crs,
            "affineTransform": dict(zip(affine_keys, transform, strict=True)),
            "dimensions": {"width": width, "height": height},
        },
    }
    if bands is not None:
        request["bandIds"] = bands
    return ee.data.computePixels(request)


def export_table_to_gcs(
    collection: ee.FeatureCollection,
    *,
    bucket: str,
    file_name_prefix: str,
    description: str | None = None,
    file_format: Literal["CSV", "GeoJSON", "SHP", "KML"] = "CSV",
    selectors: list[str] | None = None,
    skip_existing: bool = True,
    start: bool = True,
) -> ee.batch.Task | None:
    """Export a FeatureCollection to Cloud Storage as a table file.

    Args:
        collection: FeatureCollection to export.
        bucket: Destination bucket name (no ``gs://``); always caller-supplied.
        file_name_prefix: Object prefix without extension; sanitised.
        description: Task description; defaults to the prefix. Sanitised to EE's rules (≤ 100 chars).
        file_format: ``"CSV"``, ``"GeoJSON"``, ``"SHP"`` or ``"KML"``.
        selectors: Properties to write, in order; all properties if None.
        skip_existing: Return None without exporting when ``<prefix>.<ext>`` already exists. Needs google-cloud-storage.
        start: Start the task (default True); False returns the unstarted task.

    Returns:
        ee.batch.Task | None. The (started) export task, or None when skipped.

    Raises:
        ValueError: If ``file_format`` is not supported.
    """
    if file_format not in GCS_TABLE_FORMATS:
        raise ValueError(
            f"file_format must be one of {tuple(GCS_TABLE_FORMATS)}, "
            f"got {file_format!r}."
        )
    prefix = sanitize_file_name_prefix(file_name_prefix)
    task_description = sanitize_task_description(description or prefix)

    name = f"{prefix}.{GCS_TABLE_FORMATS[file_format]}"
    if skip_existing and gcs_object_exists(bucket, name):
        logger.info("Skipping export: gs://%s/%s exists", bucket, name)
        return None

    extra: dict[str, Any] = {}
    if selectors is not None:
        extra["selectors"] = list(selectors)
    task = ee.batch.Export.table.toCloudStorage(
        collection=collection,
        description=task_description,
        bucket=bucket,
        fileNamePrefix=prefix,
        fileFormat=file_format,
        **extra,
    )
    if start:
        task.start()
        logger.info("Export started: gs://%s/%s", bucket, name)
    return task


def validate_table_dest(dest: str, bucket: str | None) -> None:
    """Check a ``dest`` / ``bucket`` pair for ``export_csv_table``.

    Args:
        dest: ``"drive"`` or ``"gcs"``.
        bucket: Destination bucket; required for ``"gcs"``.

    Returns:
        None.

    Raises:
        ValueError: If ``dest`` is unknown, or ``"gcs"`` is given without a bucket.
    """
    if dest not in ("drive", "gcs"):
        raise ValueError(f"dest must be 'drive' or 'gcs', got {dest!r}.")
    if dest == "gcs" and not bucket:
        raise ValueError("bucket is required when dest='gcs'.")


def export_csv_table(
    collection: ee.FeatureCollection,
    *,
    dest: Literal["drive", "gcs"],
    prefix: str,
    name: str,
    selectors: Sequence[str],
    bucket: str | None = None,
    skip_existing: bool = True,
    start: bool = True,
) -> ee.batch.Task | None:
    """Export feature rows as a CSV to Cloud Storage or Google Drive.

    Args:
        collection: Rows to export.
        dest: ``"gcs"`` uses ``export_table_to_gcs``; ``"drive"`` exports to a Drive folder.
        prefix: Object prefix in ``gs://<bucket>/<prefix>/<name>.csv``, or Drive folder for ``<name>.csv``.
        name: File name without extension.
        selectors: Columns to write, in order.
        bucket: Destination bucket (required for ``"gcs"``; omit ``gs://``).
        skip_existing: For GCS, skip when the CSV already exists.
        start: Start the task (default True); False leaves it unstarted.

    Returns:
        The export task, or None when skipped.

    Raises:
        ValueError: If the destination is unknown or GCS is selected without a bucket.
    """
    validate_table_dest(dest, bucket)
    if dest == "gcs":
        return export_table_to_gcs(
            collection,
            bucket=str(bucket),
            file_name_prefix=f"{prefix}/{name}",
            selectors=list(selectors),
            skip_existing=skip_existing,
            start=start,
        )
    task = ee.batch.Export.table.toDrive(
        collection=collection,
        description=sanitize_task_description(f"{prefix}_{name}"),
        folder=prefix,
        fileNamePrefix=sanitize_file_name_prefix(name),
        fileFormat="CSV",
        selectors=list(selectors),
    )
    if start:
        task.start()
        logger.info("Export started: Drive %s/%s.csv", prefix, name)
    return task


# --------------------------------------------------------------------------- #
# Per-site composite stacks + band manifest                                    #
# --------------------------------------------------------------------------- #
_SITE_NAME_RE = re.compile(f"^{SITE_EXPORT_NAME_PATTERN}$")
_HASHED_MANIFEST_KEYS = (
    "manifest_version",
    "file",
    "region_id",
    "product",
    "crs",
    "crs_transform",
    "dtype",
    "nodata",
    "bands",
)


@dataclass(frozen=True)
class ExportRecord:
    """Outcome of one per-site export from ``export_composites_per_site``.

    Attributes:
        region_id: The region's ``id_property`` value.
        object_name: Object name of the (unsharded) tif in the bucket.
        manifest_name: Object name of the JSON band manifest next to it.
        manifest: The manifest dict (written to ``manifest_name`` when the task starts).
        task: The export task, or None when skipped / pending.
        status: ``"started"``, ``"unstarted"`` (``start=False``; call ``write_export_manifest`` after starting it), ``"skipped"`` (tif + matching manifest exist) or ``"pending"`` (matching manifest without its tif, and its task is still queued or running, or its state cannot be checked).
    """

    region_id: str
    object_name: str
    manifest_name: str
    manifest: dict[str, Any]
    task: ee.batch.Task | None
    status: Literal["started", "unstarted", "skipped", "pending"]


def _validate_site_name(value: Any, what: str) -> str:
    if isinstance(value, int) and not isinstance(value, bool):
        value = str(value)
    if not isinstance(value, str) or not _SITE_NAME_RE.match(value):
        raise ValueError(
            f"{what} {value!r} must match {SITE_EXPORT_NAME_PATTERN} (letters, digits, "
            "underscores; no hyphens, which clash with EE's shard suffix)."
        )
    return value


def _plain_number(value: float) -> float | int:
    return int(value) if float(value).is_integer() else float(value)


def build_band_entries(
    bands: Sequence[str],
    *,
    scale_factor: float = SITE_EXPORT_SCALE_FACTOR,
    unscaled_bands: Sequence[str] = SITE_EXPORT_UNSCALED_BANDS,
    band_meta: Mapping[str, Mapping[str, Any]] | None = None,
) -> list[dict[str, Any]]:
    """Build a manifest entry for each band in stack order.

    Args:
        bands: Stack band names in export order (e.g. from ``image.bandNames()``).
        scale_factor: Multiplier recorded for scaled bands (default 10000).
        unscaled_bands: Exact names or case-sensitive fnmatch patterns for bands with factor 1; unmatched entries are ignored.
            Default ``SITE_EXPORT_UNSCALED_BANDS``: ``clear_count``, ``obs_doy_*`` and ``obs_gap*`` name patterns.
        band_meta: Optional values keyed by band, copied verbatim as uninterpreted fields.

    Returns:
        Entries with a 1-based ``index``, ``name``, ``scale_factor``, zero ``offset`` and any supplied metadata.

    Raises:
        ValueError: If metadata names an unknown band or sets ``index``, ``name``, ``scale_factor`` or ``offset``.
    """
    meta = dict(band_meta or {})
    unknown = sorted(set(meta) - set(bands))
    if unknown:
        raise ValueError(f"band_meta names bands not in the image: {unknown}.")
    unscaled = {
        name
        for name in bands
        if any(fnmatch.fnmatchcase(name, pattern) for pattern in unscaled_bands)
    }
    entries: list[dict[str, Any]] = []
    for index, name in enumerate(bands, start=1):
        extra = dict(meta.get(name, {}))
        clash = sorted(set(extra) & set(MANIFEST_RESERVED_BAND_KEYS))
        if clash:
            raise ValueError(
                f"band_meta[{name!r}] may not set reserved keys {clash}; "
                "they are derived from the export parameters."
            )
        factor = 1 if name in unscaled else _plain_number(scale_factor)
        entry: dict[str, Any] = {
            "index": index,
            "name": name,
            "scale_factor": factor,
            "offset": 0,
        }
        entry.update(extra)
        entries.append(entry)
    return entries


def manifest_params_hash(manifest: Mapping[str, Any]) -> str:
    """Hash a manifest's export parameters and band list for repeatable comparisons.

    Use canonical JSON of ``manifest_version``, ``file``, ``region_id``, ``product``, ``crs``,
    ``crs_transform``, ``dtype``, ``nodata`` and ``bands`` (including all band metadata).

    Args:
        manifest: Manifest from ``build_site_manifest``; ``created``, ``eetools_version`` and the hash itself are not hashed.

    Returns:
        Hex SHA-256 digest, identical for identical parameters (not a file checksum; that is the GCS MD5).
    """
    payload = {key: manifest[key] for key in _HASHED_MANIFEST_KEYS}
    canonical = json.dumps(payload, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def build_site_manifest(
    *,
    region_id: str,
    product: str,
    file: str,
    crs: str,
    crs_transform: Sequence[float],
    dtype: str,
    nodata: float,
    bands: list[dict[str, Any]],
) -> dict[str, Any]:
    """Assemble the JSON band manifest for one per-site stack.

    Args:
        region_id: Region id the stack covers.
        product: Product name.
        file: Basename of the unsharded tif, e.g. ``"s01_s2.tif"``.
        crs: CRS code of the stack.
        crs_transform: EE-order affine ``[xScale, xShear, xTranslation, yShear, yScale, yTranslation]``.
        dtype: Stored pixel type.
        nodata: No-data value (of the stored values).
        bands: Band entries from ``build_band_entries``.

    Returns:
        dict. The manifest, including ``manifest_version``, ``eetools_version``, ``params_hash`` and a UTC ``created`` timestamp.
    """
    from eetools import __version__

    manifest: dict[str, Any] = {
        "manifest_version": MANIFEST_VERSION,
        "file": file,
        "region_id": region_id,
        "product": product,
        "crs": crs,
        "crs_transform": [_plain_number(v) for v in crs_transform],
        "dtype": dtype,
        "nodata": _plain_number(nodata),
        "bands": bands,
        "eetools_version": __version__,
    }
    manifest["params_hash"] = manifest_params_hash(manifest)
    manifest["created"] = (
        datetime.now(timezone.utc)
        .replace(microsecond=0)
        .isoformat()
        .replace("+00:00", "Z")
    )
    return manifest


def _scale_stack(
    image: ee.Image, entries: list[dict[str, Any]], dtype: str
) -> ee.Image:
    parts = []
    for entry in entries:
        band = image.select(entry["name"])
        if entry["scale_factor"] != 1:
            band = band.multiply(entry["scale_factor"])
        if dtype == "int16":
            band = band.round()  # the int16 cast would otherwise truncate
        parts.append(band)
    return ee.Image.cat(parts).rename([entry["name"] for entry in entries])


def _region_info(
    regions: ee.FeatureCollection, id_property: str, crs: str
) -> list[tuple[Any, list[list[float]]]]:
    proj = ee.Projection(crs)

    def _info(feature: ee.Feature) -> ee.Feature:
        feature = ee.Feature(feature)
        ring = feature.geometry().bounds(1, proj).coordinates().get(0)
        return ee.Feature(None, {"region_id": feature.get(id_property), "ring": ring})

    # One request for every region's id and bounds, instead of one per region.
    info = cast(dict, ee.FeatureCollection(regions).map(_info).getInfo())
    props = [f["properties"] for f in info["features"]]
    return [(p.get("region_id"), p["ring"]) for p in props]


def _read_manifest(bucket: str, name: str) -> dict[str, Any] | None:
    blob = _gcs_client(get_project()).bucket(bucket).blob(name)
    if not blob.exists():
        return None
    return cast(dict, json.loads(blob.download_as_text()))


def _export_objects(bucket: str, stem: str) -> list[Any]:
    pattern = re.compile(re.escape(stem) + r"(\.tif|\.json|-\d{10}-\d{10}\.tif)$")
    blobs = _gcs_client(get_project()).list_blobs(bucket, prefix=stem)
    return [blob for blob in blobs if pattern.fullmatch(blob.name)]


def write_export_manifest(bucket: str, record: ExportRecord) -> str:
    """Write an export's JSON band manifest beside its GeoTIFF.

    ``export_composites_per_site`` calls this when it starts a task.
    For ``start=False``, call it yourself after starting the task.

    Args:
        bucket: Bucket receiving the stack.
        record: Per-region record whose manifest gains the EE ``task_id`` for retry checks, outside ``params_hash``.

    Returns:
        The manifest's ``gs://`` URI.
    """
    if record.task is not None and record.task.id:
        record.manifest["task_id"] = record.task.id
    blob = _gcs_client(get_project()).bucket(bucket).blob(record.manifest_name)
    blob.upload_from_string(
        json.dumps(record.manifest, indent=2), content_type="application/json"
    )
    return f"gs://{bucket}/{record.manifest_name}"


def _task_state(task_id: str) -> str | None:
    """EE operation state of a batch task, or None if it cannot be found."""
    project = get_project()
    if project is None:
        logger.info("No EE project configured; cannot look up task %s", task_id)
        return None
    name = f"projects/{project}/operations/{task_id}"
    try:
        operation = ee.data.getOperation(name)
    except ee.EEException as err:  # unknown id, expired history, other project
        logger.info("Task %s not found (%s)", task_id, err)
        return None
    return cast(str | None, operation.get("metadata", {}).get("state"))


def _delete_export_objects(bucket: str, stem: str) -> None:
    for blob in _export_objects(bucket, stem):
        logger.info("Deleting stale gs://%s/%s", bucket, blob.name)
        blob.delete()


def _pending_state(
    bucket: str, stem: str, manifest: Mapping[str, Any]
) -> Literal["pending"] | None:
    """Resolve a matching manifest without a tif from its task's state."""
    task_id = manifest.get("task_id")
    if not task_id:
        logger.info(
            "gs://%s/%s: manifest has no task_id (written before eetools 0.7.2); "
            "cannot check its task, treating it as pending.",
            bucket,
            stem,
        )
        return "pending"
    state = _task_state(task_id)
    if state in EE_TASK_DEAD_STATES:
        logger.warning(
            "gs://%s/%s: task %s is %s; resubmitting.", bucket, stem, task_id, state
        )
        _delete_export_objects(bucket, stem)
        return None
    if state == EE_TASK_SUCCEEDED_STATE:
        raise RuntimeError(
            f"gs://{bucket}/{stem}: task {task_id} succeeded but its tif is missing "
            "(deleted, or exported elsewhere). Not resubmitting; pass overwrite=True "
            "with skip_existing=False, or delete the manifest, to export it again."
        )
    return "pending"


def _existing_state(
    bucket: str, stem: str, params_hash: str, overwrite: bool
) -> Literal["skipped", "pending"] | None:
    tif_exists = any(
        gcs_object_exists(bucket, name)
        for name in (f"{stem}.tif", f"{stem}{GCS_FIRST_SHARD_SUFFIX}.tif")
    )
    old = _read_manifest(bucket, f"{stem}.json")
    if old is None and not tif_exists:
        return None
    if old is not None and old.get("params_hash") == params_hash:
        return "skipped" if tif_exists else _pending_state(bucket, stem, old)
    if not overwrite:
        reason = "has no manifest" if old is None else "used different parameters"
        raise ValueError(
            f"gs://{bucket}/{stem}: the existing export {reason}. Pass "
            "overwrite=True to replace it (its tif, shards and manifest are deleted)."
        )
    _delete_export_objects(bucket, stem)
    return None


def export_composites_per_site(
    image: ee.Image,
    regions: ee.FeatureCollection,
    *,
    id_property: str = "site_id",
    product: str,
    bucket: str,
    prefix: str,
    crs: str,
    scale: float,
    dtype: Literal["int16", "float32"] = "int16",
    scale_factor: float = SITE_EXPORT_SCALE_FACTOR,
    unscaled_bands: Sequence[str] = SITE_EXPORT_UNSCALED_BANDS,
    nodata: float | None = None,
    band_meta: Mapping[str, Mapping[str, Any]] | None = None,
    skip_existing: bool = True,
    overwrite: bool = False,
    start: bool = True,
    lineage: Mapping[str, Any] | None = None,
    band_names: Sequence[str] | None = None,
) -> list[ExportRecord]:
    """Export one multiband GeoTIFF and JSON band manifest per region to Cloud Storage.

    Make one ``getInfo()`` call for region IDs and bounds, and one for band names unless supplied.
    Check EE task status when resolving a matching manifest with a task ID and no tif (no EECU).

    Args:
        image: One prebuilt stack of all periods or indices, e.g. from ``toBands()`` or explicit ``<metric>_<period>`` renames.
        regions: Prebuilt window polygons; export all pixels intersecting their bounds on the ``snapped_transform`` grid,
            treating edges within 1e-6 pixels of a grid line as aligned.
        id_property: Unique region property (default ``site_id``) written as ``region_id``; values must match ``[A-Za-z0-9_]+``.
        product: Product name matching ``[A-Za-z0-9_]+``.
        bucket: Required destination bucket name without ``gs://``.
        prefix: Sanitized path prefix for ``gs://<bucket>/<prefix>/<product>/<region_id>_<product>.{tif,json}``.
        crs: Output CRS (e.g. project UTM zone); the manifest affine is in EE order (``rasterio.Affine(*t)``), not GDAL order.
        scale: Pixel size in CRS units; exports with the same CRS and scale share a grid.
        dtype: Stored pixel type (``"int16"`` by default or ``"float32"``); round multiplied values before casting to int16.
        scale_factor: Multiplier for scaled bands (default 10000); decode as ``stored / scale_factor + offset`` (offset is 0).
        unscaled_bands: Exact names or fnmatch patterns for factor 1; unmatched entries are ignored.
            Default ``SITE_EXPORT_UNSCALED_BANDS``: ``clear_count``, ``obs_doy_*`` and ``obs_gap*`` name patterns.
        nodata: Stored (post-scaling) fill value; defaults to -32768 for int16 and -9999 for float32.
        band_meta: Optional per-band fields (e.g. ``metric``, ``period_type``, ``period``, ``unit``, ``source``) copied verbatim.
            Use these fields to identify bands by meaning, since names such as ``clear_count`` contain underscores.
        skip_existing: By default, skip a tif or first shard with matching ``params_hash`` (see ``manifest_params_hash``); without a tif, retry FAILED, CANCELLING
            or CANCELLED tasks after deleting stale output, and leave queued, running, unknown or ID-less tasks pending.
        overwrite: Under skip checks, delete the tif, shards and manifest for conflicting output and export again.
            With ``skip_existing=False``, submit the export without checking or deleting existing output.
        start: By default, start tasks and write manifests with unhashed ``task_id``, potentially before the tifs appear.
            False writes no new outputs; start each task yourself, then call ``write_export_manifest``.
        lineage: Optional ``lineage`` from e.g. ``compositing.collection_lineage``, keyed by region ID with a ``"*"`` fallback.
            Omitted when unset for a region and excluded from the hash; skipped and pending regions keep their existing manifests.
        band_names: Select bands by name in export order; a missing band fails the export task. None reads ``image.bandNames()``.
            Supply names if resolving a large lazy stack would exceed EE's interactive memory.

    Returns:
        One record per region in collection order, with a v1 manifest, 1-based band indices and the unsharded basename as ``file``.

    Raises:
        ValueError: If names are invalid, region IDs repeat, dtype is unknown, scale or factor is nonpositive, metadata is invalid,
            band names are empty or duplicated, or an existing export lacks a matching hash and overwrite is disabled.
        RuntimeError: If the matching manifest's task succeeded but its tif is missing; the task is not resubmitted.
    """
    _validate_site_name(product, "product")
    if dtype not in SITE_EXPORT_DTYPES:
        raise ValueError(f"dtype must be one of {SITE_EXPORT_DTYPES}, got {dtype!r}.")
    if scale <= 0 or scale_factor <= 0:
        raise ValueError("scale and scale_factor must be > 0.")
    fill = _resolve_nodata(dtype, nodata)
    base = sanitize_file_name_prefix(f"{prefix}/{product}")

    image = ee.Image(image)
    if band_names is not None:
        bands = [str(b) for b in band_names]
        if not bands or len(set(bands)) != len(bands):
            raise ValueError("band_names must be non-empty and unique.")
    else:
        bands = cast(list, image.bandNames().getInfo())
    entries = build_band_entries(
        bands,
        scale_factor=scale_factor,
        unscaled_bands=unscaled_bands,
        band_meta=band_meta,
    )
    stack = _scale_stack(image, entries, dtype)

    infos = _region_info(regions, id_property, crs)
    region_ids = [_validate_site_name(raw, id_property) for raw, _ in infos]
    duplicates = sorted({rid for rid in region_ids if region_ids.count(rid) > 1})
    if duplicates:
        raise ValueError(f"Duplicate {id_property} values: {duplicates}.")

    records: list[ExportRecord] = []
    for (_, ring), region_id in zip(infos, region_ids):
        transform = _transform_from_ring(ring, scale)
        basename = f"{region_id}_{product}"
        stem = f"{base}/{basename}"
        manifest = build_site_manifest(
            region_id=region_id,
            product=product,
            file=f"{basename}.tif",
            crs=crs,
            crs_transform=transform,
            dtype=dtype,
            nodata=fill,
            bands=entries,
        )
        if lineage is not None:
            region_lineage = lineage.get(region_id, lineage.get("*"))
            if region_lineage is not None:
                manifest["lineage"] = region_lineage
        shape = _grid_shape(ring, transform)
        size = len(bands) * shape[0] * shape[1] * SITE_EXPORT_DTYPE_BYTES[dtype]
        if size > SITE_EXPORT_WARN_BYTES:
            warnings.warn(
                f"{basename}: ~{size / 1e9:.1f} GB uncompressed "
                f"({len(bands)} bands); consider splitting the product.",
                stacklevel=2,
            )

        state = (
            _existing_state(bucket, stem, manifest["params_hash"], overwrite)
            if skip_existing
            else None
        )
        if state is not None:
            logger.info("%s: %s", stem, state)
            records.append(
                ExportRecord(
                    region_id, f"{stem}.tif", f"{stem}.json", manifest, None, state
                )
            )
            continue

        # Export over the snapped pixel rectangle, not the polygon, so the tif's
        # origin and size are exactly those of the manifest's grid.
        task = export_image_to_gcs(
            stack,
            _grid_region(transform, shape, crs),
            bucket=bucket,
            file_name_prefix=stem,
            crs=crs,
            crs_transform=transform,
            dtype=dtype,
            nodata=fill,
            skip_existing=False,
            start=start,
        )
        record = ExportRecord(
            region_id,
            f"{stem}.tif",
            f"{stem}.json",
            manifest,
            task,
            "started" if start else "unstarted",
        )
        if start:
            write_export_manifest(bucket, record)
        records.append(record)
    return records
