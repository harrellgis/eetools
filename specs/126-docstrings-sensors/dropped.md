# Removed docstring rationale

## src/eetools/sensors/indices.py

- `src/eetools/sensors/indices.py:<module>` These follow the Awesome Spectral Indices (ASI) standard — Montero et al. 2023, *Scientific Data* (doi:10.1038/s41597-023-02096-0) — the catalogue behind the ``spyndex``/``eemont`` ecosystem.
- `src/eetools/sensors/indices.py:<module>` eetools computes them natively (server-side ``ee.Image`` ops) rather than depending on spyndex; each function's docstring records the canonical ASI ``short_name`` and the original-paper reference so the formulas stay traceable to the standard.
- `src/eetools/sensors/indices.py:calc_bsi` Uses .expression() rather than normalizedDifference because the numerator and denominator are band sums and BSI is validly negative over vegetated surfaces.
- `src/eetools/sensors/indices.py:calc_msavi2` Unlike SAVI it needs no tunable L — the soil-adjustment is derived inductively — which suits mixed grassland/bare-soil conditions where a fixed L is hard to choose.
- `src/eetools/sensors/indices.py:calc_msavi2` Uses .expression() (a square root over band sums, not a normalized difference).
- `src/eetools/sensors/indices.py:calc_ci_red_edge` Uses .expression() (a band ratio, not a normalized difference) and, like NDRE, needs a red-edge band, so it computes only where the band map has 'red_edge' (Sentinel-2, HLS S30).

## src/eetools/sensors/texture.py

- `src/eetools/sensors/texture.py:<module>` It wraps ``ee.Image.glcmTexture`` and ``reduceNeighborhood`` to remove GEE's failure modes.
- `src/eetools/sensors/texture.py:<module>` ``maxcorr`` is emitted but never computed, and ``inertia`` duplicates ``contrast``; both are rejected at validation time.
- `src/eetools/sensors/texture.py:<module>` Pinning the input (``reproject``/``setDefaultProjection``) does not fix this; only reprojecting the texture output does, which :func:`calc_texture` offers via ``pin_scale=True``.
- `src/eetools/sensors/texture.py:glcm_radius` The same ``window_m`` gives extent-matched windows across sensors, e.g. 750 m -> r=37 at 10 m, r=12 at 30 m, r=1 at 250 m.
- `src/eetools/sensors/texture.py:calc_first_order_texture` ``mean`` and ``sd`` are computed on the **unquantized** band with a combined ``reduceNeighborhood``; ``ent1`` (first-order entropy) runs ``ee.Image.entropy`` on the **quantized** band, which also needs integer input.
- `src/eetools/sensors/texture.py:calc_first_order_texture` Variance is omitted because it is redundant with ``sd``.
- `src/eetools/sensors/texture.py:calc_texture` The main texture entry point.
- `src/eetools/sensors/texture.py:calc_texture` ``window_m`` has no default; choose it from the ecological scale:
- `src/eetools/sensors/texture.py:calc_texture` For map display or ``reduceRegion``/sampling at any other scale, set ``pin_scale=True`` (about 55% more EECU on a 10 m export, where it changes nothing).
- `src/eetools/sensors/texture.py:calc_texture` The input is NOT reprojected: pinning the input does not fix the window extent and only adds cost.

## src/eetools/sensors/masking.py

- `src/eetools/sensors/masking.py:<module>` The spectral water mask and the mask-application logic are identical for Sentinel-2, Landsat, and HLS apart from the NIR band name, so they live here and each sensor module wraps them with its band name.
- `src/eetools/sensors/masking.py:<module>` Keeping one implementation means a threshold or logic change happens in exactly one place.

## src/eetools/sensors/sentinel/masking.py

- `src/eetools/sensors/sentinel/masking.py:<module>` ``s2cloudless``: s2cloudless probability > ``CLD_PRB_THRESH`` plus a dark-NIR shadow projection and morphological opening (the eetools default before 0.11.0).
- `src/eetools/sensors/sentinel/masking.py:add_cs_plus_mask` Cloud Score+ already scores shadows, haze and thin cirrus, so no shadow projection or morphology is applied (Google's recommended usage).

## src/eetools/sensors/sentinel1/timescan.py

- `src/eetools/sensors/sentinel1/timescan.py:build_s1_timescan` The band set and order match the GEE book A3.2 mangrove timescans.

## src/eetools/sensors/sentinel1/preprocessing.py

- `src/eetools/sensors/sentinel1/preprocessing.py:get_s1_grd_collection` COPERNICUS/S1_GRD is a heterogeneous collection — scenes vary in polarization, instrument mode, resolution, and orbit pass.
- `src/eetools/sensors/sentinel1/preprocessing.py:get_s1_grd_collection` This filters to a single consistent set (requested polarizations present, one instrument mode, one orbit pass) before selecting the backscatter bands, because mixing them produces band-presence errors and nonsensical composites.
- `src/eetools/sensors/sentinel1/preprocessing.py:get_s1_grd_collection` No spectral indices are added (SAR backscatter is not reflectance).

## src/eetools/sensors/sentinel1/masking.py

- `src/eetools/sensors/sentinel1/masking.py:apply_speckle_filter` GRD scenes are calibrated and terrain-corrected but not speckle-filtered.
- `src/eetools/sensors/sentinel1/masking.py:apply_speckle_filter` A focal median suppresses speckle while preserving edges and, because the median commutes with the monotonic dB log transform, it is unbiased in dB (unlike a focal mean, which would need to be computed in linear power space to avoid bias).

## src/eetools/sensors/dswx/masking.py

- `src/eetools/sensors/dswx/masking.py:mask_invalid_classes` (The GEE catalog's S1 sample code wrongly reuses the HLS 252 threshold.)

## src/eetools/sensors/hansen/preprocessing.py

- `src/eetools/sensors/hansen/preprocessing.py:get_forest_change_image` This is the base loader the other functions build on, so the asset is referenced in exactly one place.

## src/eetools/sensors/modis/preprocessing.py

- `src/eetools/sensors/modis/preprocessing.py:get_mcd12q2` Meant for an SOS cross-check, not as the primary SOS.

## src/eetools/sensors/bii/preprocessing.py

- `src/eetools/sensors/bii/preprocessing.py:_land_use_intensity` Land Use Intensity is undefined for certain land-use classes, so those classes (``BII_EXCLUDED_LAND_USE_CLASSES``) are masked out of the intensity band.
- `src/eetools/sensors/bii/preprocessing.py:get_bii_image` Mirrors the published sat-io processing: the per-resolution ImageCollection is flattened with ``toBands()`` and renamed, the per-taxon BII bands are self-masked (zeros dropped), the Land Use Intensity band is masked for excluded land-use classes, and the global BII validity mask is applied.

## src/eetools/sensors/canopy_height/preprocessing.py

- `src/eetools/sensors/canopy_height/preprocessing.py:get_canopy_height` Pass ``asset`` to load another CHM instead, e.g. a per-project Meta/WRI CHMv2 clip (``projects/<p>/assets/chmv2_...``).
- `src/eetools/sensors/canopy_height/preprocessing.py:get_eth_canopy_height_2020` ETH Global Canopy Height 2020 (10 m, Sentinel-2 + GEDI) and its uncertainty.
- `src/eetools/sensors/canopy_height/preprocessing.py:get_eth_canopy_height_2020` Static 2020 baseline from Lang et al. (2023).
- `src/eetools/sensors/canopy_height/preprocessing.py:get_glad_canopy_height_2019` GLAD Global Forest Canopy Height 2019 (30 m, GEDI + Landsat), mosaicked.
- `src/eetools/sensors/canopy_height/preprocessing.py:get_glad_canopy_height_2019` Static 2019 baseline (Potapov et al.).
- `src/eetools/sensors/canopy_height/preprocessing.py:woody_fraction_from_chm` Gotcha: ``reduceResolution`` defaults to ``maxPixels=64``, but 10 m from 1 m needs 100 input pixels per output pixel, so the default here is 256.

## src/eetools/sensors/chirps/preprocessing.py

- `src/eetools/sensors/chirps/preprocessing.py:export_daily_rainfall_table` Each daily image of each version is reduced over every region (``reduceRegions`` mean at ``scale``) into rows with columns ``date`` (YYYY-MM-DD), ``region_id`` (the ``id_property`` value), ``ppt_mm`` (mm/day; empty where a region has no data) and ``chirps_version``.

## src/eetools/sensors/dem/preprocessing.py

- `src/eetools/sensors/dem/preprocessing.py:get_copernicus_dem` This is the canonical elevation source for the package.
- `src/eetools/sensors/dem/preprocessing.py:get_copernicus_dem` The GLO30 product is a tiled ``ee.ImageCollection``; the tiles are mosaicked and the mosaic is pinned to the dataset's native projection so downstream terrain analysis runs at the native 30 m scale and CRS (a flat mosaic otherwise defaults to a 1-degree projection, which would make slope/aspect meaningless).

## src/eetools/sensors/esa_cci_biomass/preprocessing.py

- `src/eetools/sensors/esa_cci_biomass/preprocessing.py:get_esa_cci_agb` Map years are 2007, 2010 and 2015-2022 (``ESA_CCI_AGB_YEARS``); v7 (2023-24) is not in EE.
- `src/eetools/sensors/esa_cci_biomass/preprocessing.py:get_esa_cci_agb_change` Only the published pairs (``ESA_CCI_AGB_DIFF_PAIRS``: consecutive years 2015-2022, 2007-2010 and 2010-2020) are allowed, because other pairs have no uncertainty layer.

## src/eetools/sensors/isda/preprocessing.py

- `src/eetools/sensors/isda/preprocessing.py:get_soil_texture` These are condition-independent edaphic predictors (unlike soil carbon).
- `src/eetools/sensors/isda/preprocessing.py:get_soil_texture` Sand and clay are stored as integer % with no back-transform (checked against the catalog 2026-11-05); the texture class is the USDA texture class code.

## src/eetools/sensors/palsar/preprocessing.py

- `src/eetools/sensors/palsar/preprocessing.py:palsar2_dn_to_db` gamma0 dB = 10 * log10(DN^2) - 83.0 (JAXA calibration), computed as 20 * log10(DN) - 83.0.
- `src/eetools/sensors/palsar/preprocessing.py:get_palsar2_scansar` Each scene is converted with ``palsar2_scansar_to_gamma0``.
- `src/eetools/sensors/palsar/preprocessing.py:get_palsar2_scansar` ScanSAR scenes mix incidence angles, look directions and soil-moisture states, so comparing different seasons confounds structure with moisture.

## src/eetools/sensors/terraclimate/preprocessing.py

- `src/eetools/sensors/terraclimate/preprocessing.py:terraclimate_climatology_from_mean` Annual totals are the mean monthly value x 12, so aridity ``(P - PET) / PET`` is the same whether computed on monthly means or annual sums.

## src/eetools/sensors/vecea/preprocessing.py

- `src/eetools/sensors/vecea/preprocessing.py:<module>` LICENCE: the Zenodo deposit (10.5281/zenodo.11125645) says CC BY 4.0, but the bundled 2015 terms forbid redistribution and commercial use without permission, so the default asset is private.
- `src/eetools/sensors/vecea/preprocessing.py:<module>` To use it under another project, rebuild it (``constants.VECEA_REPRODUCE_STEPS``): download ``pnv_vecea_v2_0_<Country>_raster.zip`` from Zenodo, upload ``pnv_vecea_v2_0_<Country>.tif`` as an image asset with pyramiding policy MODE, then set ``EETOOLS_VECEA_ASSET`` or pass ``asset_id=`` / ``asset_overrides={"vecea": ...}``.

## src/eetools/sensors/wdpa/preprocessing.py

- `src/eetools/sensors/wdpa/preprocessing.py:keep_polygon_geometries` WDPA features can carry GeometryCollection geometries that mix polygons with lines; a Shapefile cannot hold multiple geometry types in one file, so coerce to the polygon parts before a SHP export.
- `src/eetools/sensors/wdpa/preprocessing.py:keep_polygon_geometries` WDPA polygon features always have at least one polygon part; a feature with none would become empty.
- `src/eetools/sensors/wdpa/preprocessing.py:export_wdpa_in_aoi_to_drive` Convenience wrapper over get_wdpa_in_aoi + eetools.io.export_table_to_drive: it builds the AOI-filtered protected-area collection, starts a Drive table-export task, and returns the collection.
- `src/eetools/sensors/wdpa/preprocessing.py:export_wdpa_to_drive` Convenience wrapper over get_wdpa_collection + eetools.io.export_table_to_drive.
- `src/eetools/sensors/wdpa/preprocessing.py:export_wdpa_to_drive` At least one of ``country`` or ``identifier`` must be given — exporting the full global WDPA (>200k features) is refused to avoid an accidental enormous export.

## Review round (Claude)
- `woody_fraction_from_chm`: "export_composites_per_site scales fractions to int16" (covered by export_composites_per_site's own scale_factor doc).
