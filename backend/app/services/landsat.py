"""QA-masked Landsat 8/9 Collection 2 Level-2 evidence processing."""

from __future__ import annotations

from app.settings import env
import hashlib
import json
import logging
import os
import tempfile
import zipfile
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import httpx
import numpy as np
import rasterio
from rasterio.enums import Resampling
from rasterio.warp import calculate_default_transform, reproject, transform_bounds
from shapely.geometry import shape

from app.services.geospatial import (
    KELVIN_TO_CELSIUS,
    LANDSAT_SR_OFFSET,
    LANDSAT_SR_SCALE,
    LANDSAT_ST_OFFSET_KELVIN,
    LANDSAT_ST_SCALE,
)

logger = logging.getLogger("heatwise.landsat")

COLLECTIONS = (
    "LANDSAT/LC08/C02/T1_L2",
    "LANDSAT/LC09/C02/T1_L2",
)
CRS = "EPSG:32643"
OUTPUT_RESOLUTION_M = 30
THERMAL_NATIVE_RESOLUTION_M = 100
MAX_OUTPUT_PIXELS = 2_000_000
QA_RADSAT_USED_BANDS = sum(1 << bit for bit in (2, 3, 4, 5, 9))
QA_PIXEL_MASK = sum(1 << bit for bit in range(6))
RASTER_NODATA = -9999.0
DISPLAY_SIZE = 64


def landsat_valid_mask(
    qa_pixel: np.ndarray,
    qa_radsat: np.ndarray,
    st_qa: np.ndarray,
    st_b10: np.ndarray,
    max_st_qa_k: float = 2.0,
) -> np.ndarray:
    """Return clear, unsaturated pixels with valid ST and acceptable ST uncertainty."""
    qa = np.asarray(qa_pixel, dtype=np.uint16)
    saturation = np.asarray(qa_radsat, dtype=np.uint16)
    uncertainty = np.asarray(st_qa, dtype=float) * 0.01
    thermal = np.asarray(st_b10, dtype=float)
    return (
        ((qa & QA_PIXEL_MASK) == 0)
        & ((saturation & QA_RADSAT_USED_BANDS) == 0)
        & (uncertainty <= max_st_qa_k)
        & (thermal > 0)
        & np.isfinite(uncertainty)
    )


def scale_landsat_bands(
    st_b10: np.ndarray,
    sr_b4: np.ndarray,
    sr_b5: np.ndarray,
    sr_b6: np.ndarray,
    valid: np.ndarray,
) -> dict[str, np.ndarray]:
    """Scale ST and surface reflectance before deriving measured LST and indices."""
    valid_mask = np.asarray(valid, dtype=bool)
    lst = (
        np.asarray(st_b10, dtype=float) * LANDSAT_ST_SCALE
        + LANDSAT_ST_OFFSET_KELVIN
        + KELVIN_TO_CELSIUS
    )
    red = np.asarray(sr_b4, dtype=float) * LANDSAT_SR_SCALE + LANDSAT_SR_OFFSET
    nir = np.asarray(sr_b5, dtype=float) * LANDSAT_SR_SCALE + LANDSAT_SR_OFFSET
    swir = np.asarray(sr_b6, dtype=float) * LANDSAT_SR_SCALE + LANDSAT_SR_OFFSET

    def normalized_difference(a: np.ndarray, b: np.ndarray) -> np.ndarray:
        denominator = a + b
        out = np.full(np.broadcast_shapes(a.shape, b.shape), np.nan, dtype=float)
        np.divide(a - b, denominator, out=out, where=np.abs(denominator) > 1e-10)
        return out

    return {
        "lst": np.where(valid_mask, lst, np.nan),
        "ndvi": np.where(valid_mask, normalized_difference(nir, red), np.nan),
        "ndbi": np.where(valid_mask, normalized_difference(swir, nir), np.nan),
    }


def _cache_dir() -> Path:
    """One cache location for ingestion, verification, analysis and downloads."""
    configured = env("LANDSAT_CACHE_DIR")
    # Default to <repo_root>/backend/data/landsat
    data_dir = Path(env("HEATWISE_DATA_DIR", Path(__file__).resolve().parents[2] / "data"))
    path = Path(configured) if configured else data_dir / "landsat"
    path.mkdir(parents=True, exist_ok=True)
    return path


def _cache_key(
    boundary: dict[str, Any],
    start: str,
    end: str,
    cloud_cover_max: float,
    st_qa_max_k: float,
    rural_boundary: dict[str, Any] | None,
    project: str,
) -> str:
    request = {
        "pipeline_version": 5,
        "aoi": boundary,
        "collections": COLLECTIONS,
        "cloud_cover_max": float(cloud_cover_max),
        "end": end,
        "project": project,
        "rural_aoi": rural_boundary,
        "start": start,
        "st_qa_max_k": float(st_qa_max_k),
        "output_crs": CRS,
        "output_resolution_m": OUTPUT_RESOLUTION_M,
    }
    encoded = json.dumps(request, sort_keys=True, separators=(",", ":")).encode()
    return hashlib.sha256(encoded).hexdigest()


def _estimate_output_pixels(boundary: dict[str, Any]) -> int:
    geometry = shape(boundary)
    left, bottom, right, top = transform_bounds(
        "EPSG:4326", CRS, *geometry.bounds, densify_pts=21
    )
    width = int(np.ceil((right - left) / OUTPUT_RESOLUTION_M))
    height = int(np.ceil((top - bottom) / OUTPUT_RESOLUTION_M))
    pixels = width * height
    if pixels < 1:
        raise ValueError("The Landsat AOI is too small to produce a 30 m raster.")
    if pixels > MAX_OUTPUT_PIXELS:
        raise ValueError(
            f"Landsat AOI needs about {pixels:,} output pixels; the safe download limit is "
            f"{MAX_OUTPUT_PIXELS:,}. Submit a smaller AOI."
        )
    return pixels


def _initialize_earth_engine(project: str):
    import ee
    import google.auth

    credentials, adc_project = google.auth.default(
        scopes=["https://www.googleapis.com/auth/earthengine"]
    )
    if not credentials:
        raise RuntimeError("Google Application Default Credentials are unavailable.")
    ee.Initialize(credentials, project=project or adc_project)
    return ee


def adc_credentials_available() -> bool:
    """Report ADC presence without returning credentials or tokens."""
    import google.auth

    try:
        credentials, _ = google.auth.default(
            scopes=["https://www.googleapis.com/auth/earthengine"]
        )
        return credentials is not None
    except (google.auth.exceptions.GoogleAuthError, OSError, ValueError):
        return False


def _masked_scene(ee: Any, image: Any, max_st_qa_k: float) -> Any:
    image = ee.Image(image)
    qa_pixel = image.select("QA_PIXEL")
    qa_radsat = image.select("QA_RADSAT")
    clear = qa_pixel.bitwiseAnd(QA_PIXEL_MASK).eq(0)
    unsaturated = qa_radsat.bitwiseAnd(QA_RADSAT_USED_BANDS).eq(0)
    st_qa_k = image.select("ST_QA").multiply(0.01)
    valid = (
        clear.And(unsaturated)
        .And(st_qa_k.lte(max_st_qa_k))
        .And(image.select("ST_B10").gt(0))
    )

    red = image.select("SR_B4").multiply(LANDSAT_SR_SCALE).add(LANDSAT_SR_OFFSET)
    nir = image.select("SR_B5").multiply(LANDSAT_SR_SCALE).add(LANDSAT_SR_OFFSET)
    swir = image.select("SR_B6").multiply(LANDSAT_SR_SCALE).add(LANDSAT_SR_OFFSET)
    lst = (
        image.select("ST_B10")
        .multiply(LANDSAT_ST_SCALE)
        .add(LANDSAT_ST_OFFSET_KELVIN)
        .add(KELVIN_TO_CELSIUS)
        .rename("lst")
    )
    ndvi = nir.subtract(red).divide(nir.add(red)).rename("ndvi")
    ndbi = swir.subtract(nir).divide(swir.add(nir)).rename("ndbi")
    return ee.Image(
        lst.addBands(ndvi)
        .addBands(ndbi)
        .updateMask(valid)
        .copyProperties(
            image,
            [
                "system:index",
                "system:time_start",
                "SPACECRAFT_ID",
                "PROCESSING_LEVEL",
                "CLOUD_COVER",
                "WRS_PATH",
                "WRS_ROW",
            ],
        )
    )


def _scene_metadata(ee: Any, image: Any):
    image = ee.Image(image)
    return ee.Feature(
        None,
        {
            "scene_id": image.get("system:index"),
            "satellite": image.get("SPACECRAFT_ID"),
            "acquisition_date_ms": image.get("system:time_start"),
            "processing_level": image.get("PROCESSING_LEVEL"),
            "cloud_cover_pct": image.get("CLOUD_COVER"),
            "wrs_path": image.get("WRS_PATH"),
            "wrs_row": image.get("WRS_ROW"),
        },
    )


def _latest_valid_scene(scenes: list[dict[str, Any]]) -> dict[str, Any] | None:
    return max(
        (
            scene
            for scene in scenes
            if scene.get("acquisition_date") and scene.get("valid_coverage_pct", 0) > 0
        ),
        key=lambda scene: scene["acquisition_date"],
        default=None,
    )


def _write_geotiff(download: bytes, path: Path, boundary: dict | None = None) -> dict[str, Any]:
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=path.parent) as temp_dir:
        downloaded = Path(temp_dir) / "download.bin"
        downloaded.write_bytes(download)
        source_path = downloaded
        if zipfile.is_zipfile(downloaded):
            with zipfile.ZipFile(downloaded) as archive:
                tif_names = [name for name in archive.namelist() if name.lower().endswith((".tif", ".tiff"))]
                if len(tif_names) != 1:
                    raise ValueError(
                        f"Expected one GeoTIFF in Earth Engine download; found {len(tif_names)}."
                    )
                archive.extract(tif_names[0], temp_dir)
                source_path = Path(temp_dir) / tif_names[0]
        temporary_output = Path(temp_dir) / "processed.tif"
        with rasterio.open(source_path) as source:
            if source.count not in (4, 5, 6):
                raise ValueError(f"Expected 4 or 5 Landsat raster bands; got {source.count}.")
            if source.crs is None:
                raise ValueError("Earth Engine raster output has no coordinate reference system.")
            if source.width * source.height > MAX_OUTPUT_PIXELS:
                raise ValueError("Earth Engine returned a raster larger than the configured safe limit.")
            data = source.read(masked=True).astype(np.float32)
            arrays = np.asarray(data.filled(np.nan))
            descriptions = list(source.descriptions)
            output_band_count = source.count - 1
            valid_mask = np.isfinite(arrays[-1]) & (arrays[-1] > 0)
            arrays = np.where(valid_mask[np.newaxis, ...], arrays[:-1], np.nan)
            default_bands = ["lst", "ndvi", "ndbi", "observation_count", "suhii"]
            names = [
                (description or "").lower()
                if (description or "").lower() in default_bands
                else default_bands[index]
                for index, description in enumerate(descriptions[:output_band_count])
            ]
            if boundary is not None and "observation_count" in names:
                from rasterio.features import geometry_mask
                from rasterio.warp import transform_geom
                inside = geometry_mask([transform_geom("EPSG:4326", source.crs, boundary)],
                                       out_shape=(source.height, source.width),
                                       transform=source.transform, invert=True)
                arrays[:, ~inside] = np.nan
                count_index = names.index("observation_count")
                arrays[count_index] = np.where(inside, np.nan_to_num(arrays[count_index], nan=0), np.nan)
            profile = source.profile.copy()
            profile.pop("blockxsize", None)
            profile.pop("blockysize", None)
            profile.update(
                driver="GTiff",
                count=output_band_count,
                dtype="float32",
                nodata=RASTER_NODATA,
                compress="deflate",
                predictor=3,
                tiled=True,
                BIGTIFF="IF_SAFER",
            )
            with rasterio.open(temporary_output, "w", **profile) as output:
                for index, array in enumerate(arrays, start=1):
                    output.write(np.where(np.isfinite(array), array, RASTER_NODATA), index)
                    output.set_band_description(index, names[index - 1])
                    if names[index - 1] == "lst":
                        output.set_band_unit(index, "°C")
        os.replace(temporary_output, path)

    with rasterio.open(path) as output:
        band_stats: dict[str, dict[str, float | int | None]] = {}
        for index, name in enumerate(output.descriptions, start=1):
            values = output.read(index, masked=True).compressed().astype(float)
            band_stats[name or f"band_{index}"] = {
                "valid_pixels": int(values.size),
                "mean": float(values.mean()) if values.size else None,
                "min": float(values.min()) if values.size else None,
                "max": float(values.max()) if values.size else None,
            }
        return {
            "crs": output.crs.to_string(),
            "transform": list(output.transform)[:6],
            "shape": [output.height, output.width],
            "bounds": list(output.bounds),
            "resolution_m": [abs(output.transform.a), abs(output.transform.e)],
            "band_names": list(output.descriptions),
            "nodata": RASTER_NODATA,
            "pixel_count": output.width * output.height,
            "band_statistics": band_stats,
        }


def _display_raster(path: Path, band_name: str) -> dict[str, Any]:
    with rasterio.open(path) as source:
        try:
            band_index = source.descriptions.index(band_name) + 1
        except ValueError as exc:
            raise ValueError(f"Raster does not contain expected band '{band_name}'.") from exc
        transform, width, height = calculate_default_transform(
            source.crs,
            "EPSG:4326",
            DISPLAY_SIZE,
            DISPLAY_SIZE,
            *source.bounds,
            dst_width=DISPLAY_SIZE,
            dst_height=DISPLAY_SIZE,
        )
        display = np.full((DISPLAY_SIZE, DISPLAY_SIZE), np.nan, dtype=np.float32)
        reproject(
            source=rasterio.band(source, band_index),
            destination=display,
            src_transform=source.transform,
            src_crs=source.crs,
            src_nodata=source.nodata,
            dst_transform=transform,
            dst_crs="EPSG:4326",
            dst_nodata=np.nan,
            resampling=Resampling.average,
        )
        rows = [
            [None if not np.isfinite(value) else round(float(value), 4) for value in row]
            for row in display
        ]
        return {
            "crs": "EPSG:4326",
            "transform": list(transform)[:6],
            "shape": [DISPLAY_SIZE, DISPLAY_SIZE],
            "values": rows,
            "bounds": list(
                transform_bounds(
                    "EPSG:4326",
                    "EPSG:4326",
                    *(
                        transform.c,
                        transform.f + transform.e * DISPLAY_SIZE,
                        transform.c + transform.a * DISPLAY_SIZE,
                        transform.f,
                    ),
                    densify_pts=21,
                )
            ),
        }


def _statistics(path: Path) -> dict[str, dict[str, float | int | None]]:
    with rasterio.open(path) as raster:
        result = {}
        for index, name in enumerate(raster.descriptions, start=1):
            values = raster.read(index, masked=True).compressed().astype(float)
            result[name or f"band_{index}"] = {
                "valid_pixels": int(values.size),
                "mean": float(values.mean()) if values.size else None,
                "min": float(values.min()) if values.size else None,
                "max": float(values.max()) if values.size else None,
            }
        return result


def process_landsat(
    boundary: dict[str, Any],
    start: str,
    end: str,
    *,
    project: str | None = None,
    cloud_cover_max: float = 30.0,
    st_qa_max_k: float = 2.0,
    rural_boundary: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Retrieve QA-filtered Landsat scenes and a masked, georeferenced 30 m composite."""
    if not isinstance(boundary, dict) or boundary.get("type") not in {"Polygon", "MultiPolygon"}:
        raise ValueError("A GeoJSON Polygon or MultiPolygon AOI is required for Landsat processing.")
    aoi_shape = shape(boundary)
    if aoi_shape.is_empty or not aoi_shape.is_valid:
        raise ValueError("Landsat AOI geometry must be non-empty and valid.")
    if not 0 <= cloud_cover_max <= 100:
        raise ValueError("cloud_cover_max must be between 0 and 100 percent.")
    if not 0 < st_qa_max_k <= 10:
        raise ValueError("st_qa_max_k must be greater than 0 and at most 10 K.")
    if rural_boundary is not None and rural_boundary.get("type") not in {"Polygon", "MultiPolygon"}:
        raise ValueError("rural_boundary must be a GeoJSON Polygon or MultiPolygon.")
    if rural_boundary is not None:
        raise ValueError("SUHII is disabled pending documented rural-reference and methodology review.")
    if rural_boundary is not None:
        rural_shape = shape(rural_boundary)
        if rural_shape.is_empty or not rural_shape.is_valid:
            raise ValueError("Rural reference geometry must be non-empty and valid.")
        if rural_shape.area <= 0 or aoi_shape.intersection(rural_shape).area / rural_shape.area > 0.1:
            raise ValueError("Rural reference geometry must be separate from the urban AOI.")
    estimated_pixels = _estimate_output_pixels(boundary)
    configured_project = project or env("EARTH_ENGINE_PROJECT")
    if not configured_project:
        raise ValueError("EARTH_ENGINE_PROJECT is required for Landsat ingestion.")

    cache_key = _cache_key(
        boundary, start, end, cloud_cover_max, st_qa_max_k, rural_boundary, configured_project
    )
    cache_dir = _cache_dir()
    raster_path = cache_dir / f"{cache_key}.tif"
    metadata_path = cache_dir / f"{cache_key}.json"
    if raster_path.is_file() and metadata_path.is_file():
        try:
            cached = json.loads(metadata_path.read_text(encoding="utf-8"))
            cached.update(
                cache={"hit": True, "key": cache_key},
            )
            cached["latest_valid_acquisition"] = _latest_valid_scene(cached.get("scenes", []))
            cached["statistics"] = _statistics(raster_path)
            cached["layers"] = _map_layers(raster_path)
            return cached
        except (OSError, ValueError, json.JSONDecodeError):
            logger.warning("Ignoring incomplete Landsat cache entry %s.", cache_key)

    ee = _initialize_earth_engine(configured_project)
    region = ee.Geometry(boundary)
    from datetime import date, timedelta

    inclusive_end = (date.fromisoformat(end) + timedelta(days=1)).isoformat()
    collection = (
        ee.ImageCollection(COLLECTIONS[0])
        .merge(ee.ImageCollection(COLLECTIONS[1]))
        .filterBounds(region)
        .filterDate(start, inclusive_end)
        .filter(ee.Filter.eq("PROCESSING_LEVEL", "L2SP"))
        .filter(ee.Filter.lte("CLOUD_COVER", cloud_cover_max))
    )
    scene_count = int(collection.size().getInfo())
    if scene_count == 0:
        raise ValueError("No L2SP Landsat 8/9 scenes meet the requested AOI, dates, and cloud threshold.")

    total_area = (
        ee.Image.pixelArea()
        .reduceRegion(
            reducer=ee.Reducer.sum(),
            geometry=region,
            scale=OUTPUT_RESOLUTION_M,
            maxPixels=MAX_OUTPUT_PIXELS * 4,
            tileScale=4,
        )
        .get("area")
    )
    total_area_m2 = ee.Number(total_area).getInfo()
    if not total_area_m2 or total_area_m2 <= 0:
        raise ValueError("Could not calculate positive AOI area for valid-pixel coverage.")

    scene_list = collection.toList(scene_count)
    scene_features = ee.FeatureCollection(
        scene_list.map(lambda image: _scene_metadata(ee, ee.Image(image)))
    ).getInfo().get("features", [])
    area_images = ee.List.sequence(0, scene_count - 1).map(
        lambda index: ee.Image.pixelArea()
        .updateMask(
            _masked_scene(
                ee,
                ee.Image(scene_list.get(index)),
                st_qa_max_k,
            )
            .select("lst")
            .mask()
        )
        .rename("valid_area_m2")
        .set("system:index", ee.Number(index).format("%d"))
    )
    area_stack = ee.ImageCollection.fromImages(area_images).toBands()
    scene_areas = area_stack.reduceRegion(
        reducer=ee.Reducer.sum(),
        geometry=region,
        scale=OUTPUT_RESOLUTION_M,
        maxPixels=MAX_OUTPUT_PIXELS * scene_count,
        tileScale=4,
    ).getInfo()
    scenes = []
    for index, feature in enumerate(scene_features):
        properties = feature.get("properties") or {}
        valid_area = scene_areas.get(f"{index}_valid_area_m2")
        coverage = (
            min(100.0, max(0.0, float(valid_area) / float(total_area_m2) * 100.0))
            if valid_area is not None
            else 0.0
        )
        acquired_ms = properties.get("acquisition_date_ms")
        acquired_at = (
            datetime.fromtimestamp(float(acquired_ms) / 1000, timezone.utc).isoformat()
            if acquired_ms is not None
            else None
        )
        scene_id = properties.get("scene_id")
        satellite = properties.get("satellite")
        scenes.append(
            {
                "scene_id": scene_id,
                "satellite": satellite,
                "acquisition_date": acquired_at,
                "processing_level": properties.get("processing_level"),
                "cloud_cover_pct": properties.get("cloud_cover_pct"),
                "valid_coverage_pct": round(coverage, 3),
                "valid_area_m2": float(valid_area) if valid_area is not None else 0.0,
                "processing_status": "included" if coverage > 0 else "no_valid_pixels",
                "wrs_path": properties.get("wrs_path"),
                "wrs_row": properties.get("wrs_row"),
                "source": "USGS Landsat Collection 2 Level-2 via Google Earth Engine",
            }
        )
    if not scenes:
        raise ValueError("Earth Engine returned no per-scene quality metadata for the selected scenes.")

    masked_collection = collection.map(lambda image: _masked_scene(ee, image, st_qa_max_k))
    composite = masked_collection.median()
    composite = composite.addBands(masked_collection.select("lst").count().rename("observation_count"))
    rural_lst = None
    if rural_boundary is not None:
        rural_region = ee.Geometry(rural_boundary)
        rural_lst = composite.select("lst").reduceRegion(
            reducer=ee.Reducer.median(),
            geometry=rural_region,
            scale=OUTPUT_RESOLUTION_M,
            maxPixels=MAX_OUTPUT_PIXELS * 4,
            tileScale=4,
        ).get("lst")
        rural_value = ee.Number(rural_lst).getInfo()
        if rural_value is None or not np.isfinite(float(rural_value)):
            raise ValueError("Rural reference AOI contains no quality-filtered Landsat LST pixels.")
        composite = composite.addBands(
            composite.select("lst").subtract(ee.Image.constant(rural_value)).rename("suhii")
        )

    composite = composite.clip(region)
    composite_valid_area_m2 = (
        ee.Image.pixelArea()
        .updateMask(composite.select("lst").mask())
        .rename("valid_area_m2")
        .reduceRegion(
            reducer=ee.Reducer.sum(),
            geometry=region,
            scale=OUTPUT_RESOLUTION_M,
            maxPixels=MAX_OUTPUT_PIXELS * 4,
            tileScale=4,
        )
        .get("valid_area_m2")
    )
    valid_area_m2 = ee.Number(composite_valid_area_m2).getInfo()
    if valid_area_m2 is None or valid_area_m2 <= 0:
        raise ValueError("No valid Landsat composite pixels remain inside the requested AOI.")

    selected_bands = ["lst", "ndvi", "ndbi", "observation_count"] + (["suhii"] if rural_boundary is not None else [])
    valid_mask = (
        composite.select("lst")
        .mask()
        .unmask(0, False)
        .clip(region)
        .rename("valid_mask")
    )
    download_image = composite.select(selected_bands).addBands(valid_mask)
    url = download_image.getDownloadURL(
        {
            "name": f"heatwise-landsat-{cache_key[:12]}",
            "region": region,
            "scale": OUTPUT_RESOLUTION_M,
            "crs": CRS,
            "format": "GEO_TIFF",
            "formatOptions": {"noData": RASTER_NODATA},
        }
    )
    response = httpx.get(url, timeout=180, follow_redirects=True)
    response.raise_for_status()
    raster_metadata = _write_geotiff(response.content, raster_path, boundary)
    if raster_metadata["shape"][0] * raster_metadata["shape"][1] > estimated_pixels * 1.5:
        raster_path.unlink(missing_ok=True)
        raise ValueError("Earth Engine raster dimensions exceeded the requested AOI safety estimate.")

    with rasterio.open(raster_path) as raster:
        lst_index = raster.descriptions.index("lst") + 1
        valid_pixels = int(raster.read_masks(lst_index).astype(bool).sum())
    if valid_pixels == 0:
        raster_path.unlink(missing_ok=True)
        raise ValueError("No valid Landsat LST pixels remain after QA and ST uncertainty masking.")
    valid_coverage_pct = min(
        100.0, float(valid_area_m2) / float(total_area_m2) * 100.0
    )

    scene_valid = [scene["valid_coverage_pct"] for scene in scenes if scene["valid_coverage_pct"] > 0]
    latest = max(
        (scene for scene in scenes if scene["acquisition_date"]),
        key=lambda scene: scene["acquisition_date"],
        default=None,
    )
    latest_valid = _latest_valid_scene(scenes)
    rural_reference = None
    if rural_boundary is not None:
        rural_lst_value = ee.Number(rural_lst).getInfo()
        rural_reference = {
            "geometry": rural_boundary,
            "lst_median_c": float(rural_lst_value),
            "method": (
                "Median of quality-masked LST pixels within the separate rural reference AOI "
                "from the same date-window median composite. SUHII = urban LST - rural median LST."
            ),
        }

    acquisition_dates = sorted(
        {scene["acquisition_date"] for scene in scenes if scene["acquisition_date"]}
    )
    result = {
        "source": "Landsat 8/9 Collection 2 Level-2",
        "synthetic": False,
        "status": "processed",
        "metadata": {
            "source": "Landsat 8/9 Collection 2 Level-2",
            "synthetic": False,
            "status": "processed",
            "kind": "observed",
            "acquisition_dates": acquisition_dates,
            "resolution_m": OUTPUT_RESOLUTION_M,
            "processing": (
                "QA_PIXEL bits 0-5; selected-band QA_RADSAT saturation; "
                f"ST_QA <= {st_qa_max_k:g} K; USGS Collection 2 scaling; "
                "period median composite."
            ),
            "quality": (
                f"{valid_coverage_pct:.3f}% valid LST coverage after QA; "
                f"{scene_count} L2SP scenes selected with cloud cover <= {cloud_cover_max:g}%."
            ),
            "coverage": f"{valid_pixels} of approximately {int(total_area_m2 / OUTPUT_RESOLUTION_M**2)} AOI pixels valid",
            "limitations": [
                "Thermal surface temperature is not ambient air temperature.",
                "The 30 m output grid contains Landsat thermal data whose native sampling is 100 m.",
            ],
        },
        "scene_count": scene_count,
        "product_type": "single_scene" if len(scene_valid) == 1 else "multi_scene_composite",
        "compositing_method": "per-pixel median of QA-masked observations",
        "is_live_temperature": False,
        "scenes": scenes,
        "requested_period": [start, end],
        "cloud_cover_max_pct": cloud_cover_max,
        "st_qa_max_k": st_qa_max_k,
        "aoi": boundary,
        "aoi_area_m2": float(total_area_m2),
        "valid_pixel_coverage_pct": round(valid_coverage_pct, 3),
        "valid_pixel_count": valid_pixels,
        "scene_coverage_pct": {
            "mean": round(float(np.mean(scene_valid)), 3) if scene_valid else 0.0,
            "min": round(float(np.min(scene_valid)), 3) if scene_valid else 0.0,
            "max": round(float(np.max(scene_valid)), 3) if scene_valid else 0.0,
            "scenes_with_valid_pixels": len(scene_valid),
        },
        "latest_acquisition": latest,
        "latest_valid_acquisition": latest_valid,
        "processing_level": "L2SP",
        "crs": CRS,
        "resolution_m": OUTPUT_RESOLUTION_M,
        "thermal_native_resolution_m": THERMAL_NATIVE_RESOLUTION_M,
        "raster": raster_metadata,
        "statistics": _statistics(raster_path),
        "cache": {"hit": False, "key": cache_key},
        "rural_reference": rural_reference,
        "limitations": [
            "Landsat ST_B10 is natively sampled at 100 m and distributed on the Level-2 30 m grid; the 30 m output does not imply 30 m thermal detail.",
            "The output is a median composite over the requested period, not a single-date or seasonally normalized observation.",
            "SUHII is omitted unless a separate rural reference AOI is supplied; when supplied, it uses the period-composite rural median.",
            "Predicted heat and modelled air temperature are not contained in or substituted for the observed Landsat LST raster.",
        ],
        "provenance": {
            "source": "USGS Landsat Collection 2 Level-2 via Google Earth Engine",
            "project": configured_project,
            "collections": list(COLLECTIONS),
            "retrieved_at": datetime.now(timezone.utc).isoformat(),
            "qa_pixel_masked_bits": [0, 1, 2, 3, 4, 5],
            "qa_radsat_masked_bits": [2, 3, 4, 5, 9],
            "st_qa_max_k": st_qa_max_k,
            "cloud_cover_max_pct": cloud_cover_max,
        },
    }
    result["layers"] = _map_layers(raster_path)
    metadata_to_cache = {key: value for key, value in result.items() if key != "layers"}
    metadata_path.write_text(json.dumps(metadata_to_cache, allow_nan=False), encoding="utf-8")
    return result


def _map_layers(raster_path: Path) -> list[dict[str, Any]]:
    layers = []
    definitions = {
        "lst": ("Observed Landsat land-surface temperature", "°C"),
        "ndvi": ("Observed Landsat vegetation index", "index"),
        "ndbi": ("Observed Landsat built-up index", "index"),
        "suhii": ("Landsat SUHII relative to rural reference", "°C"),
        "observation_count": ("Valid Landsat observation count", "observations"),
    }
    with rasterio.open(raster_path) as raster:
        available_bands = set(raster.descriptions)
        native_crs = str(raster.crs)
    for band_name, (name, unit) in definitions.items():
        if band_name not in available_bands:
            continue
        layers.append(
            {
                "id": band_name,
                "name": name,
                "variable": band_name,
                "kind": "observed",
                "unit": unit,
                "raster": _display_raster(raster_path, band_name),
                "native_raster": {
                    "format": "GeoTIFF",
                    "band": band_name,
                    "crs": native_crs,
                    "resolution_m": OUTPUT_RESOLUTION_M,
                },
            }
        )
    return layers
