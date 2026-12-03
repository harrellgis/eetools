import re
from collections.abc import Sequence
from datetime import datetime, timezone
from typing import Any, cast

import ee

from eetools.constants import (
    CLEAR_COUNT_BAND,
    COMPOSITE_QA_LAYERS,
    LINEAGE_MAX_SCENES,
    LINEAGE_PROPERTIES,
    OBS_DOY_BAND,
    OBS_DOY_BANDS,
    OBS_GAP_BAND,
)
from eetools.utils import get_season_window, validate_season_months

# --------------------------------------------------------------------------- #
# Private helpers                                                              #
# --------------------------------------------------------------------------- #


def _match_percentile(composite_stat: str) -> re.Match[str] | None:
    return re.fullmatch(r"p([1-9][0-9]?)", composite_stat)


def _validate_composite_stat(composite_stat: str) -> None:
    valid = {"mean", "median", "sum", "max", "min"}
    if composite_stat not in valid and not _match_percentile(composite_stat):
        raise ValueError(
            f"composite_stat must be one of {sorted(valid)} or 'pNN' (percentile, NN 1–99)"
        )


def _apply_stat(collection: ee.ImageCollection, composite_stat: str) -> ee.Image:
    if composite_stat == "mean":
        return collection.mean()
    if composite_stat == "median":
        return collection.median()
    if composite_stat == "sum":
        return collection.sum()
    if composite_stat == "max":
        return collection.max()
    if composite_stat == "min":
        return collection.min()
    percentile = _match_percentile(composite_stat)
    if percentile:
        reducer = ee.Reducer.percentile([int(percentile[1])])
        return collection.reduce(reducer).regexpRename(f"_{composite_stat}$", "")
    raise ValueError(f"Unsupported composite_stat: {composite_stat}")


def _composite(
    collection: ee.ImageCollection,
    bands: list[str],
    composite_stat: str,
    layers: Sequence[str],
    start: Any = None,
    end: Any = None,
) -> ee.Image:
    # `collection` is already band-selected. QA layers are computed on the first
    # band's mask (masked = cloud/shadow/invalid); see _qa_layer_images.
    if not layers:
        return _apply_stat(collection, composite_stat)
    col = _with_obs_doy(collection, bands[0], layers, start)
    source = collection if col is collection else col.select(bands)
    composite = _apply_stat(source, composite_stat)
    extra = _qa_layer_images(col, bands, layers, start, end, zero_count=False)
    return composite.addBands(extra[0] if len(extra) == 1 else ee.Image.cat(extra))


def _time_windows(
    start_date: str | ee.Date,
    end_date: str | ee.Date,
    temporal_scale: str,
    months_per_period: int = 1,
) -> ee.FeatureCollection:
    if type(months_per_period) is not int or months_per_period < 1:
        raise ValueError("months_per_period must be an integer >= 1")
    if temporal_scale == "annual" and months_per_period != 1:
        raise ValueError("months_per_period must be 1 for annual composites")

    start = ee.Date(start_date)
    end = ee.Date(end_date)

    if temporal_scale == "annual":
        start_year = ee.Number.parse(start.format("YYYY"))
        end_year = ee.Number.parse(end.advance(-1, "day").format("YYYY"))
        offsets = ee.List.sequence(0, end_year.subtract(start_year))

        def make_window(offset: ee.Number) -> ee.Feature:
            offset = ee.Number(offset)
            window_start = ee.Date.fromYMD(start_year.add(offset), 1, 1)
            return ee.Feature(
                None,
                {
                    "window_start": window_start.millis(),
                    "window_end": window_start.advance(1, "year").millis(),
                    "date": window_start.format("YYYY-MM-dd"),
                    "year": window_start.get("year"),
                    "month": None,
                    "day": None,
                },
            )

    elif temporal_scale == "monthly":
        # Count whole calendar months in [start, end) rather than relying on
        # ee.Date.difference(unit="month"), which uses an average month length
        # (~30.44 days) and truncates — dropping the final window whenever the
        # span includes 31-day months. advance(-1, "day") makes the end
        # exclusive, mirroring the annual branch.
        last_day = end.advance(-1, "day")
        start_months = ee.Number(start.get("year")).multiply(12).add(start.get("month"))
        end_months = (
            ee.Number(last_day.get("year")).multiply(12).add(last_day.get("month"))
        )
        n_months = end_months.subtract(start_months).add(1)
        offsets = ee.List.sequence(0, n_months.subtract(1), months_per_period)

        def make_window(offset: ee.Number) -> ee.Feature:
            offset = ee.Number(offset)
            window_start = start.advance(offset, "month")
            return ee.Feature(
                None,
                {
                    "window_start": window_start.millis(),
                    "window_end": start.advance(
                        offset.add(months_per_period), "month"
                    ).millis(),
                    "date": window_start.format("YYYY-MM-dd"),
                    "year": window_start.get("year"),
                    "month": window_start.get("month"),
                    "day": None,
                },
            )

    else:
        raise ValueError("temporal_scale must be either 'annual' or 'monthly'")

    return ee.FeatureCollection(offsets.map(make_window))


# --------------------------------------------------------------------------- #
# Compositing                                                                  #
# --------------------------------------------------------------------------- #


def build_composite(
    collection: ee.ImageCollection,
    bands: list[str],
    composite_stat: str = "median",
    add_clear_count: bool = False,
    qa_layers: Sequence[str] = (),
) -> ee.Image:
    """Reduce an already date-filtered ImageCollection to one composite image.

    For multi-period compositing use :func:`build_period_composites`, :func:`build_seasonal_composites` or
    :func:`build_period_stack`.

    Args:
        collection: Images to composite.
        bands: Bands to select before compositing.
        composite_stat: 'mean', 'median' (default), 'sum', 'max', 'min', or 'pNN' (percentile, NN 1–99).
        add_clear_count: Add uint16 ``clear_count``, unmasked observations of the first band per pixel (cloud-free
            observations for a cloud-masked collection); same as ``"clear_count"`` in ``qa_layers``.
        qa_layers: ``"clear_count"`` and/or ``"doy"`` (see :func:`build_period_stack`); without a window ``obs_doy_*`` is the calendar day of year (restarts at 1 on 1 January). ``"gap"`` needs a window and is not available here.

    Returns:
        ee.Image of the composited bands, then the requested QA bands (``clear_count`` uint16, masked where 0; ``obs_doy_*`` float).

    Raises:
        ValueError: If composite_stat is not 'mean', 'median', 'sum', 'max', 'min', or 'pNN' (percentile, NN 1–99), qa_layers names an unknown layer, or ``"gap"`` is requested.
    """
    _validate_composite_stat(composite_stat)
    layers = _resolve_qa_layers(add_clear_count, qa_layers)
    if "gap" in layers:
        raise ValueError(
            "qa_layers 'gap' needs a window; use build_period_stack, "
            "build_period_composites or build_seasonal_composites."
        )
    return _composite(
        ee.ImageCollection(collection).select(bands),
        bands,
        composite_stat,
        layers,
    )


PERIOD_BAND_NAME = "{band}_{label}"


def _validate_periods(
    bands: Sequence[str], periods: Sequence[tuple[str, Any, Any]], band_name: str
) -> list[str]:
    if not bands:
        raise ValueError("bands must name at least one band.")
    if not periods:
        raise ValueError("periods must hold at least one (label, start, end).")
    labels = [str(p[0]) for p in periods]
    if len(set(labels)) != len(labels):
        raise ValueError(f"period labels must be unique; got {labels}")
    if "{band}" not in band_name or "{label}" not in band_name:
        raise ValueError("band_name must contain '{band}' and '{label}'.")
    return labels


def _resolve_qa_layers(add_clear_count: bool, qa_layers: Sequence[str]) -> list[str]:
    """QA layers in output order; ``add_clear_count`` is the same as ``"clear_count"``."""
    if isinstance(qa_layers, str):
        raise ValueError("qa_layers must be a sequence of names, e.g. ('doy',).")
    unknown = sorted(set(qa_layers) - set(COMPOSITE_QA_LAYERS))
    if unknown:
        raise ValueError(
            f"unknown qa_layers {unknown}; choose from {list(COMPOSITE_QA_LAYERS)}"
        )
    wanted = set(qa_layers) | ({"clear_count"} if add_clear_count else set())
    return [layer for layer in COMPOSITE_QA_LAYERS if layer in wanted]


def _qa_band_names(layers: Sequence[str]) -> list[str]:
    names = {
        "clear_count": [CLEAR_COUNT_BAND],
        "doy": list(OBS_DOY_BANDS),
        "gap": [OBS_GAP_BAND],
    }
    return [n for layer in layers for n in names[layer]]


def period_stack_band_names(
    bands: Sequence[str],
    labels: Sequence[str],
    add_clear_count: bool = False,
    band_name: str = PERIOD_BAND_NAME,
    qa_layers: Sequence[str] = (),
) -> list[str]:
    """The band names :func:`build_period_stack` writes, in order (client-side, no EE).

    Args:
        bands: Composite bands, in order.
        labels: Period labels, in order.
        add_clear_count: Whether each period also has a ``clear_count`` band (same as ``"clear_count"`` in ``qa_layers``).
        band_name: Format string with ``{band}`` and ``{label}`` (default ``PERIOD_BAND_NAME``).
        qa_layers: Per-pixel QA layers, any of ``COMPOSITE_QA_LAYERS`` (``"clear_count"``, ``"doy"``, ``"gap"``).

    Returns:
        List of output band names: for each period, its bands, then ``clear_count``, then ``obs_doy_median``, ``obs_doy_min``, ``obs_doy_max``, then ``obs_gap_max`` (each when requested).

    Raises:
        ValueError: If ``qa_layers`` names an unknown layer.
    """
    layers = _resolve_qa_layers(add_clear_count, qa_layers)
    per = [*bands, *_qa_band_names(layers)]
    return [band_name.format(band=b, label=lab) for lab in labels for b in per]


def _jan1(start: Any, image: ee.Image) -> ee.Date:
    """1 January of the window's start year, or of the image's own year without a window."""
    year = (
        ee.Date(image.get("system:time_start")).get("year")
        if start is None
        else ee.Date(start).get("year")
    )
    return ee.Date.fromYMD(year, 1, 1)


def _day_number(date: ee.Date, jan1: ee.Date) -> ee.Number:
    """1-based day of ``date`` counted from ``jan1`` (1 = 1 January)."""
    return ee.Date(date).difference(jan1, "day").floor().add(1)


def _add_obs_doy(image: ee.Image, first_band: str, start: Any) -> ee.Image:
    """Add an ``obs_doy`` band: the image's day counted from 1 January of the window's
    start year (of its own year when ``start`` is None), masked where ``first_band``
    is masked (no clear observation)."""
    image = ee.Image(image)
    day = _day_number(ee.Date(image.get("system:time_start")), _jan1(start, image))
    doy = (
        ee.Image.constant(day)
        .toFloat()
        .rename(OBS_DOY_BAND)
        .updateMask(image.select(first_band).mask())
    )
    return image.addBands(doy)


def _with_obs_doy(
    col: ee.ImageCollection, first_band: str, layers: Sequence[str], start: Any
) -> ee.ImageCollection:
    if "doy" not in layers and "gap" not in layers:
        return col
    return col.map(lambda i: _add_obs_doy(i, first_band, start))


def _obs_gap(
    col: ee.ImageCollection, start: Any, end: Any, count: ee.Image
) -> ee.Image:
    """Longest interval (days) between consecutive clear observations, with the window
    start and end as boundaries; the window length where there is none."""
    jan1 = ee.Date.fromYMD(ee.Date(start).get("year"), 1, 1)
    first = _day_number(ee.Date(start), jan1)
    after = _day_number(ee.Date(end), jan1)  # first day after the window
    window = after.subtract(first)
    days = col.select(OBS_DOY_BAND).toArray().arrayProject([0])
    bounds = ee.Image.constant(first).addBands(ee.Image.constant(after)).toFloat()
    arr = days.arrayCat(bounds.toArray(), 0).arraySort()
    diffs = arr.arraySlice(0, 1).subtract(arr.arraySlice(0, 0, -1))
    gap = diffs.arrayReduce(ee.Reducer.max(), [0]).arrayGet([0])
    return gap.unmask(window).where(count.eq(0), window).toFloat().rename(OBS_GAP_BAND)


def _qa_layer_images(
    col: ee.ImageCollection,
    bands: Sequence[str],
    layers: Sequence[str],
    start: Any,
    end: Any,
    *,
    zero_count: bool,
) -> list[ee.Image]:
    """QA band images in layer order. ``col`` carries ``obs_doy`` when "doy" or "gap"
    is requested; ``zero_count`` writes clear_count 0 (not masked) without data."""
    count = col.select(bands[0]).count()
    if zero_count:
        count = count.unmask(0)
    out: list[ee.Image] = []
    for layer in layers:
        if layer == "clear_count":
            out.append(count.toUint16().rename(CLEAR_COUNT_BAND))
        elif layer == "doy":
            reducer = (
                ee.Reducer.median()
                .combine(ee.Reducer.min(), sharedInputs=True)
                .combine(ee.Reducer.max(), sharedInputs=True)
            )
            stats = col.select(OBS_DOY_BAND).reduce(reducer)
            out.append(stats.rename(list(OBS_DOY_BANDS)))
        else:  # gap
            out.append(_obs_gap(col, start, end, count.unmask(0)))
    return out


def build_period_stack(
    collection: ee.ImageCollection,
    bands: Sequence[str],
    periods: Sequence[tuple[str, str | ee.Date, str | ee.Date]],
    composite_stat: str = "median",
    add_clear_count: bool = False,
    band_name: str = PERIOD_BAND_NAME,
    qa_layers: Sequence[str] = (),
) -> ee.Image:
    """Composite each named period into one multi-band image, keeping empty periods as masked bands.

    Use it when the band list must depend on the arguments alone (export stacks with manifests or hashes);
    bands are cast to float first so empty-period placeholders merge (values unchanged).

    Args:
        collection: Images to composite (e.g. a cloud-masked Sentinel-2 collection); each needs ``system:time_start`` for "doy"/"gap".
        bands: Bands to composite, in output order; the QA layers are computed on the first band's mask (its clear observations).
        periods: (label, start, end) per period, end exclusive; dates as 'YYYY-MM-DD' strings or ee.Date. Labels must be unique and are written into the band names.
        composite_stat: 'mean', 'median' (default), 'sum', 'max', 'min', or 'pNN' (percentile, NN 1–99). An empty period or a pixel without a clear observation is masked.
        add_clear_count: Add a uint16 ``clear_count`` band per period (0 where no clear observation); same as ``"clear_count"`` in ``qa_layers``.
        band_name: Format string for output band names, with ``{band}`` and ``{label}`` (default ``PERIOD_BAND_NAME``, ``{band}_{label}``); QA bands are named the same way.
        qa_layers: Any of ``COMPOSITE_QA_LAYERS``: ``"clear_count"``; ``"doy"`` (``obs_doy_median/min/max`` of clear observations, day 1 = 1 January of the period's start year, continuing past 365/366; not "the date of the median value", about one extra band of cost);
            ``"gap"`` (``obs_gap_max``, longest gap in days between clear observations with the period bounds as ends, as in FORCE; 0 at the start for a first-day observation, the period length when none; a per-pixel sort, costlier than "doy").

    Returns:
        ee.Image with the bands of :func:`period_stack_band_names`, period by period. Composite, ``obs_doy_*`` and ``obs_gap_max`` bands are float; ``clear_count`` bands are uint16.

    Raises:
        ValueError: If composite_stat is invalid (use 'pNN' for percentiles with NN 1–99), bands or periods are empty, period labels repeat, band_name lacks a placeholder, or qa_layers names an unknown layer.
    """
    _validate_composite_stat(composite_stat)
    bands = list(bands)
    labels = _validate_periods(bands, periods, band_name)
    layers = _resolve_qa_layers(add_clear_count, qa_layers)
    days = "doy" in layers or "gap" in layers

    col = ee.ImageCollection(collection).select(bands)
    placeholder = [*bands, OBS_DOY_BAND] if days else bands
    empty = ee.Image.constant([0] * len(placeholder)).rename(placeholder).toFloat()
    empty_col = ee.ImageCollection([empty.updateMask(ee.Image(0))])

    parts = []
    for label, (_, start, end) in zip(labels, periods, strict=True):
        sub = col.filterDate(start, end).map(lambda i: ee.Image(i).toFloat())
        merged = _with_obs_doy(sub, bands[0], layers, start).merge(empty_col)
        comp = _apply_stat(merged.select(bands), composite_stat)
        extra = _qa_layer_images(merged, bands, layers, start, end, zero_count=True)
        if extra:
            comp = comp.addBands(extra[0] if len(extra) == 1 else ee.Image.cat(extra))
        names = period_stack_band_names(
            bands, [label], band_name=band_name, qa_layers=layers
        )
        per = [*bands, *_qa_band_names(layers)]
        parts.append(comp.select(per).rename(names))
    return ee.Image.cat(parts)


def _iso_from_millis(value: Any) -> str | None:
    if not isinstance(value, (int, float)):
        return None
    dt = datetime.fromtimestamp(value / 1000, tz=timezone.utc).replace(microsecond=0)
    return dt.isoformat().replace("+00:00", "Z")


def collection_lineage(
    collection: ee.ImageCollection,
    periods: Sequence[tuple[str, str | ee.Date, str | ee.Date]],
    *,
    region: ee.Geometry | None = None,
    properties: Sequence[str] = LINEAGE_PROPERTIES,
    max_scenes: int = LINEAGE_MAX_SCENES,
) -> dict[str, dict[str, Any]]:
    """List the scenes in each period of a collection as plain Python, with one ``getInfo``.

    Metadata only (essentially no EECU), after any scene filter already applied; a listed scene may still be
    masked over a pixel (per-pixel use is ``build_period_stack``'s ``clear_count``/``doy``).

    Args:
        collection: Normally the collection passed to :func:`build_period_stack`.
        periods: (label, start, end) per period, end exclusive, as for :func:`build_period_stack`.
        region: Optional ee.Geometry; only scenes intersecting it are listed (e.g. one export window).
        properties: Image properties to record per scene (default ``LINEAGE_PROPERTIES``: ``system:index``, ``system:time_start``); missing ones are None.
        max_scenes: Maximum scenes listed per period (default ``LINEAGE_MAX_SCENES``).

    Returns:
        ``{label: {"start", "end", "n_scenes", "scenes": [{property: value, ..., "datetime": ISO-8601 UTC}]}}``, scenes sorted by time, for ``io.export_composites_per_site(lineage=...)`` (recorded, not hashed).

    Raises:
        ValueError: If periods are empty or labels repeat, properties is empty, or a period holds more than ``max_scenes`` scenes.
    """
    labels = _validate_periods(["_"], periods, PERIOD_BAND_NAME)
    props = list(properties)
    if not props:
        raise ValueError("properties must name at least one image property.")
    if "system:time_start" not in props:
        props.append("system:time_start")
    col = ee.ImageCollection(collection)
    if region is not None:
        col = col.filterBounds(region)

    # Feature.toDictionary() leaves out "system:" properties, so carry every property
    # under a neutral key (p0, p1, ...) and map it back client-side.
    keys = {f"p{i}": p for i, p in enumerate(props)}

    def _row(image: ee.Image) -> ee.Feature:
        image = ee.Image(image)
        return ee.Feature(None, {k: image.get(p) for k, p in keys.items()})

    per: dict[str, Any] = {}
    for label, (_, start, end) in zip(labels, periods, strict=True):
        sub = col.filterDate(start, end).sort("system:time_start")
        rows = ee.FeatureCollection(sub.map(_row)).toList(max_scenes + 1)
        per[label] = ee.Dictionary(
            {
                "start": ee.Date(start).format("YYYY-MM-dd"),
                "end": ee.Date(end).format("YYYY-MM-dd"),
                "n_scenes": sub.size(),
                "scenes": rows.map(lambda f: ee.Feature(f).toDictionary()),
            }
        )
    info = cast(dict, ee.Dictionary(per).getInfo())

    out: dict[str, dict[str, Any]] = {}
    for label in labels:
        rec = info[label]
        if int(rec["n_scenes"]) > max_scenes:
            raise ValueError(
                f"period {label!r} holds {rec['n_scenes']} scenes, more than "
                f"max_scenes={max_scenes}; narrow the region or raise max_scenes."
            )
        scenes = []
        for raw in rec["scenes"]:
            scene = {p: raw.get(k) for k, p in keys.items()}
            scene["datetime"] = _iso_from_millis(scene.get("system:time_start"))
            scenes.append(scene)
        out[label] = {
            "start": rec["start"],
            "end": rec["end"],
            "n_scenes": int(rec["n_scenes"]),
            "scenes": scenes,
        }
    return out


def build_period_composites(
    collection: ee.ImageCollection,
    bands: list[str],
    start_date: str | ee.Date,
    end_date: str | ee.Date,
    temporal_scale: str = "annual",
    composite_stat: str = "median",
    add_clear_count: bool = False,
    qa_layers: Sequence[str] = (),
    months_per_period: int = 1,
) -> ee.ImageCollection:
    """Build one composite per annual or monthly period with data.

    Args:
        collection: ee.ImageCollection to composite.
        bands: List of band names to select before compositing.
        start_date: Compositing start date as a string or ee.Date.
        end_date: Compositing end date as a string or ee.Date.
        temporal_scale: Temporal aggregation window; either 'annual' or 'monthly' (default 'annual').
        composite_stat: 'mean', 'median' (default), 'sum', 'max', 'min', or 'pNN' (percentile, NN 1–99) within each window.
        add_clear_count: Add a uint16 'clear_count' band per composite: the number of unmasked observations of the first band in ``bands`` per pixel in that period (image_count only counts scenes). Same as ``"clear_count"`` in ``qa_layers``.
        qa_layers: Per-pixel QA layers per composite (see :func:`build_period_stack`): ``"clear_count"``, ``"doy"`` (day counted from 1 January of the window's year) and ``"gap"`` (bounded by the window).
        months_per_period: Positive month count for monthly windows, which can extend past end_date; must be 1 for annual composites.

    Returns:
        ee.ImageCollection of nonempty composites with date, year, month, day, image_count, temporal_scale, composite_stat, and months_per_period properties.
    """
    _validate_composite_stat(composite_stat)
    layers = _resolve_qa_layers(add_clear_count, qa_layers)

    windows = _time_windows(start_date, end_date, temporal_scale, months_per_period)
    collection = ee.ImageCollection(collection).select(bands)

    def make_composite(feature: ee.Feature) -> ee.Image:
        feature = ee.Feature(feature)
        window_start = ee.Date(feature.get("window_start"))
        window_end = ee.Date(feature.get("window_end"))
        subset = collection.filterDate(window_start, window_end)
        image_count = subset.size()
        composite = _composite(
            subset, bands, composite_stat, layers, window_start, window_end
        )

        return ee.Image(
            ee.Algorithms.If(
                image_count.gt(0),
                composite.set(
                    {
                        "system:time_start": window_start.millis(),
                        "date": feature.get("date"),
                        "year": feature.get("year"),
                        "month": feature.get("month"),
                        "day": feature.get("day"),
                        "image_count": image_count,
                        "temporal_scale": temporal_scale,
                        "months_per_period": months_per_period,
                        "composite_stat": composite_stat,
                    }
                ),
                None,
            )
        )

    images_list = windows.toList(windows.size()).map(make_composite)
    return ee.ImageCollection.fromImages(images_list)


def build_seasonal_composites(
    collection: ee.ImageCollection,
    bands: list[str],
    start_year: int,
    end_year: int,
    season_months: tuple[int, int],
    season_name: str,
    composite_stat: str = "median",
    add_clear_count: bool = False,
    qa_layers: Sequence[str] = (),
) -> ee.ImageCollection:
    """Build per-year composites over a fixed window of consecutive months.

    Filter each year to the season window and reduce it with composite_stat.
    Omit years without imagery in the window.

    Args:
        collection: Images to composite.
        bands: Bands to select before compositing.
        start_year: First year to process, inclusive.
        end_year: Last year to process, inclusive.
        season_months: Inclusive 1-based (start, end) months in one calendar year (e.g. (3, 5)); cross-year seasons are not supported.
        season_name: Label stored as the 'season' property (e.g. 'wet', 'dry').
        composite_stat: 'mean', 'median' (default), 'sum', 'max', 'min', or 'pNN' (percentile, NN 1–99).
        add_clear_count: Include uint16 'clear_count', the per-pixel count of unmasked observations of the first band in the season, equivalent to requesting 'clear_count' in qa_layers.
        qa_layers: Per-pixel layers from :func:`build_period_stack`: 'clear_count', 'doy' (calendar day of year), and 'gap' (bounded by the season window).

    Returns:
        An ImageCollection carrying system:time_start, year, season, season_months, image_count, and composite_stat on each composite.

    Raises:
        ValueError: If composite_stat is invalid (use 'pNN' for percentiles with NN 1–99) or season_months is not a pair with 1 ≤ start ≤ end ≤ 12.
    """
    _validate_composite_stat(composite_stat)
    layers = _resolve_qa_layers(add_clear_count, qa_layers)
    start_month, end_month = validate_season_months(season_months, "season_months")

    season_label = f"{start_month}-{end_month}"
    col = ee.ImageCollection(collection).select(bands)
    years = ee.List.sequence(start_year, end_year)

    def _make_composite(year: ee.Number) -> ee.Image:
        year = ee.Number(year)
        window_start, window_end = get_season_window(year, start_month, end_month)
        subset = col.filterDate(window_start, window_end)
        image_count = subset.size()
        composite = _composite(
            subset, bands, composite_stat, layers, window_start, window_end
        )
        return ee.Image(
            ee.Algorithms.If(
                image_count.gt(0),
                composite.set(
                    {
                        "system:time_start": window_start.millis(),
                        "year": year,
                        "season": season_name,
                        "season_months": season_label,
                        "image_count": image_count,
                        "composite_stat": composite_stat,
                    }
                ),
                None,
            )
        )

    return ee.ImageCollection.fromImages(years.map(_make_composite))
