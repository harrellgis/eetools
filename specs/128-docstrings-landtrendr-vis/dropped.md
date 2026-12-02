## src/eetools/landtrendr/collection.py

`src/eetools/landtrendr/collection.py:medoid_composite`

```text
Reduce a collection to a per-pixel medoid composite (best single observation).

The medoid is the observation whose multiband value is closest (smallest summed
squared distance) to the per-band median across the window — a best-pixel reducer
that, unlike a per-band median, returns real co-registered observations.

Args:
    collection: ee.ImageCollection to composite; must contain the named bands.
    bands: Band names used both for the distance computation and the output.

Returns:
    ee.Image medoid composite containing only the named bands, cast to float32. When
    ``collection`` is empty (a LandTrendr year with zero scenes after date/sensor
    filtering) a fully-masked float32 image with the same band names is returned, so
    downstream ``.select`` / index math and the LandTrendr time series treat that year as
    all-missing rather than crashing on a 0-band image.
```

`src/eetools/landtrendr/collection.py:_harmonize_oli_to_etm`

```text
Apply the Roy et al. 2016 OLI->ETM+ transform to a common-band reflectance image.

Brings Landsat 8/9 (OLI) reflectance onto the Landsat 5/7 (TM/ETM+) baseline so a
multi-sensor annual series has no spectral step at the 2013 sensor boundary. Applies
``etm = (oli - intercept) / slope`` per band (matching the emaprlab LandTrendr.js).

Args:
    image: ee.Image with bands renamed to LANDTRENDR_COMMON_BANDS, in C2 reflectance.

Returns:
    ee.Image of harmonized reflectance with the same common band names.
```

`src/eetools/landtrendr/collection.py:_prep_scene`

```text
Scale a cloud-masked Landsat scene, rename to common bands, and harmonize OLI.

Args:
    image: Cloud-masked raw Landsat C2 L2 ee.Image (output of build_cloudfree_landsat_col).
    source_bands: The sensor's reflective bands in BLUE,GREEN,RED,NIR,SWIR1,SWIR2 order.
    is_oli: True for Landsat 8/9 (apply Roy OLI->ETM+ harmonization); False for TM/ETM+.

Returns:
    ee.Image of harmonized reflectance with LANDTRENDR_COMMON_BANDS, preserving system:time_start.
```

`src/eetools/landtrendr/collection.py:_growing_season_range`

```text
Build the [start, end) date window for a composite year.

When ``start_day <= end_day`` the window is within the calendar year. When
``start_day > end_day`` the season crosses the new year (southern-hemisphere case):
the window runs from ``year-start_day`` into ``(year+1)-end_day`` and is labelled by
``year``.

Args:
    year: Calendar year that labels the composite.
    start_day: Window start as 'MM-DD'.
    end_day: Window end as 'MM-DD'.

Returns:
    (start_date, end_date) as ee.Date; end_date is exclusive.
```

`src/eetools/landtrendr/collection.py:_natural_index`

```text
Compute a natural-signed index band on a common-band composite (no loss orientation).

Drives the generic INDEX_REGISTRY via LANDTRENDR_BAND_MAP, so any registered index whose
bands the Landsat common-band composite provides can be used (for FTV bands).

Args:
    composite: ee.Image with LANDTRENDR_COMMON_BANDS.
    index: Any INDEX_REGISTRY name computable from the common bands (see LANDTRENDR_BAND_MAP).

Returns:
    ee.Image single band named ``index``, in its natural sign.

Raises:
    ValueError: If ``index`` is unknown or requires band_map keys the common bands lack
        (e.g. a red-edge index such as NDRE/CIred_edge, which Landsat cannot provide).
```

`src/eetools/landtrendr/collection.py:_segmentation_band`

```text
Compute the loss-positive segmentation band from a common-band composite.

Orients the index so vegetation loss / disturbance is a POSITIVE delta, as LandTrendr
requires: greenness/moisture indices (dist_dir -1) are negated, while bare-soil /
burned-area indices (dist_dir +1, per LANDTRENDR_DIST_DIR) are used as-is.

Args:
    composite: ee.Image with LANDTRENDR_COMMON_BANDS.
    index: Any INDEX_REGISTRY name computable from the common bands (see LANDTRENDR_BAND_MAP).

Returns:
    ee.Image single band named ``index``, oriented so vegetation loss is positive.

Raises:
    ValueError: If ``index`` is unknown or requires band_map keys the common bands lack.
```

`src/eetools/landtrendr/collection.py:build_annual_composite`

```text
Build one harmonized, cloud-masked medoid reflectance composite for a year.

Merges the cloud-masked scenes of every requested sensor over the growing-season
window, scales + renames them to common bands (Roy-harmonizing OLI), and medoid-
composites to a single image. Sensors with no scenes in the window contribute nothing.

Args:
    aoi: Area of interest as ee.Geometry.
    year: Calendar year that labels the composite.
    start_day: Growing-season window start as 'MM-DD' (default full year).
    end_day: Growing-season window end as 'MM-DD'; if before start_day the window crosses the new year.
    sensors: Landsat sensors to fuse (keys of LANDTRENDR_SENSORS).

Returns:
    ee.Image medoid composite with LANDTRENDR_COMMON_BANDS and system:time_start set to the year.
```

`src/eetools/landtrendr/collection.py:build_landtrendr_collection`

```text
Build the annual one-image-per-year input collection for LandTrendr.

For each year in ``[start_year, end_year]`` it builds a multi-sensor harmonized medoid
composite, then assembles the LandTrendr input image: band 1 is the loss-positive
``segmentation_index`` (the band LandTrendr segments), band 2 is an internal
natural-signed duplicate of the segmentation index (LANDTRENDR_SEGMENTATION_SELF_BAND),
followed by any natural-signed fit-to-vertices (FTV) index bands. The self-duplicate
exists purely so get_fitted_stack(index=None) can recover the segmentation index's own
DENSE annual fitted trajectory via the FTV mechanism, instead of the raw "LandTrendr"
band's fitted-value row, which is only populated for years a pixel had a valid
(unmasked) observation and is therefore genuinely ragged per pixel.

Args:
    aoi: Area of interest as ee.Geometry.
    start_year: First composite year (inclusive).
    end_year: Last composite year (inclusive).
    segmentation_index: Index LandTrendr segments on; any INDEX_REGISTRY index computable
        from the Landsat common bands (see LANDTRENDR_BAND_MAP), oriented loss-positive via
        LANDTRENDR_DIST_DIR (default 'NBR').
    ftv_indices: Additional indices to carry as natural-signed FTV bands; each any
        INDEX_REGISTRY index computable from the common bands, and different from
        segmentation_index. Default none.
    start_day: Growing-season window start as 'MM-DD' (default full year).
    end_day: Growing-season window end as 'MM-DD' (crosses the new year if before start_day).
    sensors: Landsat sensors to fuse (default all of L5/L7/L8/L9).

Returns:
    ee.ImageCollection of one image per year, band order
    [segmentation_index, LANDTRENDR_SEGMENTATION_SELF_BAND, *ftv_indices], sorted by time.
```

## src/eetools/landtrendr/outputs.py

`src/eetools/landtrendr/outputs.py:get_segment_data`

```text
Extract per-segment attributes from a LandTrendr output as an array image.

Pairs consecutive vertices into segments and returns an 8-row x nSegments array, with
spectral values/magnitudes re-oriented to their NATURAL index sign (the inverse of the
loss-positive orientation used for segmentation).

Rows: 0 start year, 1 end year, 2 start value, 3 end value, 4 magnitude (natural delta,
end - start), 5 duration (years), 6 rate (delta/yr), 7 DSNR (magnitude / fit RMSE).

Args:
    lt: LandTrendr output image (must have the 'LandTrendr' band and 'rmse').
    dist_dir: Loss-orientation factor applied to band 1 at input (-1 for NBR/NDVI/NDMI); used to restore natural sign.

Returns:
    ee.Image whose single band is an 8 x nSegments array of per-segment attributes.
```

`src/eetools/landtrendr/outputs.py:get_change_map`

```text
Reduce a LandTrendr output to a single change-event image per pixel.

Selects, per pixel, the one disturbance ('loss') or recovery ('gain') segment chosen by
``sort`` (greatest/least/newest/oldest/fastest/slowest), then emits per-pixel attribute
bands and applies optional magnitude/duration/pre-value/year filters and a minimum-
mapping-unit (connected-pixel) cleanup. Magnitudes are absolute, in native index units.

Args:
    lt: LandTrendr output image.
    change_params: Overrides merged over DEFAULT_CHANGE_PARAMS (delta, sort, year, mag, dur, preval, mmu).
    dist_dir: Loss-orientation factor used by get_segment_data (default DIST_DIR).

Returns:
    ee.Image with bands 'yod' (year of detection), 'mag', 'dur', 'rate', 'dsnr', 'preval', masked to the filters/MMU.
```

## src/eetools/landtrendr/__init__.py

`src/eetools/landtrendr/__init__.py:<module>`

```text
LandTrendr annual spectral-temporal segmentation for Landsat (LT-GEE).

A method subpackage (not a sensor): build a one-image-per-year, multi-sensor harmonized
medoid collection, run ``ee.Algorithms.TemporalSegmentation.LandTrendr``, and unpack the
array-image outputs into change maps, fitted annual stacks, and per-segment attributes.
```

## src/eetools/visualization/vis_params.py

`src/eetools/visualization/vis_params.py:<module>`

```text
Ready-made Earth Engine visualization parameter dictionaries for geemap.

Each constant is a plain dict suitable for passing straight to
``geemap.Map.add_layer(layer, vis_params, name)`` (or any EE visualization call that
takes ``visParams``), so notebooks can import a styling preset instead of
reconstructing it inline.

Flavours:

* **Single-band index layers** — ``{"min", "max", "palette"}`` for the indices the
  package appends (see ``S2_INDEX_BANDS`` / ``sensors/indices.py``); ranges are the
  index value ranges (mostly -1..1).
* **RGB composites** — ``{"bands", "min", "max", "gamma"}`` referencing raw EE band
  names from ``constants.py``. ``min``/``max`` assume the **scaled-reflectance**
  output of the ``get_*_collection`` builders (which apply each sensor's scale
  factor/offset, so reflectance is ~0-1) — not raw DN.
* **Terrain** — elevation/slope/aspect/hillshade single-band layers for the
  Copernicus DEM and ``ee.Terrain`` products (see ``sensors/dem``).
* **Vector styling** — ``{"color", "width", ...}`` for site/boundary FeatureCollections.
* **Derived products** — palettes for downstream metrics (e.g. Biodiversity
  Intactness Index).

Palettes and ranges are ported from the NIP Habitat Health Metric project. They are
starter defaults; copy and tweak per AOI/season as needed.
```

`src/eetools/visualization/vis_params.py:change_vis_min_max`

```text
Return a copy of a visualization-params dict with new min/max stretch values.

Use this to re-stretch a preset (e.g. NDVI_VIS_PARAMS) for a specific AOI/index
without authoring a new dict. The input dict is not modified — the shared module-level
presets are safe to pass in.

Args:
    vis_params: A visualization-params dict (e.g. one of the *_VIS_PARAMS presets), typically containing 'min', 'max', and 'palette'.
    new_min: New minimum stretch value.
    new_max: New maximum stretch value.

Returns:
    A new dict identical to vis_params but with 'min' and 'max' set to the new values.
```
