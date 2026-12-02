## src/eetools/io.py

**`src/eetools/io.py:export_composites_per_site`**

```text
- ``manifest_version`` (currently 1) is bumped on any breaking change;
- ``task_id`` (the EE task id, written since 0.7.2) is informational and not
  part of ``params_hash``;
- ``lineage`` (since 0.14.0, only when passed) is informational and not part of
  ``params_hash``: a different scene set never forces a re-export, but it is
  visible by comparing manifests;
- ``params_hash`` covers the export parameters and band list
  (``manifest_params_hash``), not the file content (that is the GCS MD5).
A matching manifest without a tif is resolved from its
``task_id``: task FAILED, CANCELLING or CANCELLED -> the stale manifest is deleted
and the region exported again; task SUCCEEDED -> RuntimeError (the output went
missing; nothing is resubmitted silently); queued, running, not found (expired
history) or no ``task_id`` (manifests before 0.7.2) -> pending, not resubmitted.
```

**`src/eetools/io.py:fetch_stack`**

```text
A thin dispatcher, so callers don't change when another back-end is added.
A
``computePixels`` back-end is deferred; when built it must respect the request
limits (48 MB, 32k px per side, 1,024 bands), retry with backoff and keep
fewer than 40 concurrent requests.
```

**`src/eetools/io.py:snapped_transform`**

```text
The origin is the region's top-left bounds corner in ``crs`` rounded outward to
a multiple of ``scale`` (``x0 = floor(xmin / scale) * scale``,
``y0 = ceil(ymax / scale) * scale``), so every export of a project in the same
``crs`` and ``scale`` lands on one shared pixel grid, and local exactextract
weights match EE ``reduceRegions`` on that grid.
```

**`src/eetools/io.py:sanitize_task_description`**

```text
A description that is still too long is cut and
suffixed with 8 hex characters of its SHA-1, so two long names sharing a
beginning still get distinct, reproducible descriptions (no timestamps).
```

**`src/eetools/io.py:upload_shapefile_to_asset`**

```text
Earth Engine can only ingest assets from Cloud Storage, not local disk, so the
.shp and its sidecar files (.shx, .dbf, and any of .prj/.cpg/.sbn/.sbx present)
are staged together in `bucket` (via the same persistent credentials EE
authorized with — no separate GCS auth needed); EE resolves the sidecar files
automatically from the .shp object's GCS location, so only the .shp URI is
passed to `ee.data.startTableIngestion`.
```

**`src/eetools/io.py:upload_geotiff_to_asset`**

```text
Earth Engine can only ingest assets from Cloud Storage, not local disk, so the
file is first staged in `bucket` (via the same persistent credentials EE
authorized with — no separate GCS auth needed) and then ingested from there
with `ee.data.startIngestion`.
```

**`src/eetools/io.py:export_image_list_to_drive`**

```text
A convenience wrapper over export_image_to_drive for the common case of exporting
several distinct, individually-named images (e.g. a set of derived layers) to the same
Drive folder and CRS in one call.
Unlike export_image_collection_to_drive (which
exports the images of a single ImageCollection), this takes arbitrary images that each
carry their own filename and scale.
```

## src/eetools/utils.py

**`src/eetools/utils.py:generate_diff_image`**

```text
Useful for change products such as the difference in median NDVI between two
years: pass the earlier composite as image_initial and the later one as
image_final so positive values denote an increase.
```

**`src/eetools/utils.py:clip_collection_to_geometry`**

```text
With ``mask_outside=True`` (default) each image is both clipped to the geometry's
extent and masked by an AOI mask, so pixels outside an irregular boundary are
dropped — useful before reductions/exports where bounding-box bleed would skew
results.
```

**`src/eetools/utils.py:get_date_window`**

```text
Callers own the meaning of each season (e.g. 'wet' = March-June) via
``season_months``; this function only does the year/season -> date arithmetic,
so it stays agnostic to what a given AOI's seasons are.
```

## src/eetools/zonal.py

**`src/eetools/zonal.py:scene_site_rows`**

```text
For each image one ``reduceRegions(mean)`` runs over ``[bands..., valid,
footprint]``: ``valid`` is 1 where the first band is unmasked, ``footprint`` is 1
inside ``image.geometry()``, and both are 0 elsewhere, so their means are
fractions of the polygon's pixels.
```

**`src/eetools/zonal.py:summarize_class_areas`**

```text
Builds one area band per class (pixel area where the image equals that class's
code, zero elsewhere) and sums each over every region, extending each input
feature with one ``<class_name>_area_m2`` property per class map entry.
```

## src/eetools/thresholding.py

**`src/eetools/thresholding.py:canny_edge_buffer`**

```text
These pixels straddle the class boundary, so their histogram holds both classes
in similar proportions; this is the sample used by :func:`edge_otsu_threshold`,
and is useful for plotting that histogram.
```

**`src/eetools/thresholding.py:module`**

```text
Otsu picks the value that best splits a bimodal histogram into two classes
(maximum between-class sum of squares), so the threshold adapts to each scene
instead of being fixed.
Edge-based Otsu (Donchyts et al. 2016) builds that
histogram only from pixels near Canny edges, where both classes are present in
similar amounts, which keeps the split reliable when one class dominates the
region (e.g. a little water in a mostly-land scene).
```

## src/eetools/workflows.py (task 2, Claude-built: Codex usage limit)

**`run_site_timeseries`**: the full `functools.partial(get_s2_sr_collection, ...)` + `run_site_timeseries(...)` code example, condensed to a one-line builder example. Also dropped: "or the property named by the reduceRegions defaults in image_collection_to_region_stats_fc".

**`summarize_baseline_layers`**
```text
No property-based join is needed: reduceRegions already extends each input feature's existing properties, so passing its own output back in as the next reduceRegions call's collection accumulates properties across both passes.
```
(condensed to "a second reduceRegions pass over the first pass's output, so no join is needed")

**`export_baseline_layers`**
```text
(e.g. canopy height 1 m -> 10 m mean by default)
```

**`run_baseline_assessment`**
```text
Reproduces the TGBS_Kwale baseline notebook end-to-end
(terrain, canopy height, land cover, soil carbon, BII, Hansen forest-change — see build_baseline_layers)
(e.g. canopy_height 10 m mean, land_cover 10 m, bii_all 1 km)
```

**`run_seasonal_site_timeseries`**
```text
(to narrow the EE scan)
Cross-year seasons are not supported.   [kept as "in one calendar year"]
```

## src/eetools/compositing.py (task 2, Claude-built)

**`build_period_stack`**
```text
Index bands carry typed ranges (e.g. Float<-1, 1>), and Earth Engine refuses to merge them with the placeholder that keeps empty periods ("Expected a homogeneous image collection").
QA layers (qa_layers, opt-in; the defaults leave the band list unchanged)
(scene loading and masking, the main cost, is shared)
An observation on the first day gives 0 at the start
It shows a window that is "clear" only at its ends.
measure it on one window.
with a median composite each band's median can come from a different scene
```

**`collection_lineage`**
```text
which makes a changed scene set (e.g. an archive reprocessing) visible
```
