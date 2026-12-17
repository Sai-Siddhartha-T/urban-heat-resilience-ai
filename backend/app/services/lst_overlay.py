"""Render Heatwise Celsius composites on Leaflet's EPSG:3857 pixel grid."""
import numpy as np
import rasterio
from fastapi import HTTPException
from rasterio.io import MemoryFile
from rasterio.transform import array_bounds
from rasterio.warp import calculate_default_transform, transform_bounds, transform_geom
from rasterio.features import geometry_mask
from pyproj import Transformer

from app.services.landsat import _cache_dir, MAX_OUTPUT_PIXELS

CRS = "EPSG:3857"
STOPS = [(10, "#313695"), (20, "#4575b4"), (30, "#abd9e9"), (35, "#ffffbf"),
         (40, "#fdae61"), (45, "#f46d43"), (50, "#d73027"), (60, "#800026")]


def layout(src):
    if not src.crs or "lst" not in src.descriptions:
        raise HTTPException(409, "Georeferenced Landsat LST is unavailable.")
    band = src.descriptions.index("lst") + 1
    unit = src.units[band-1]
    # Earlier Heatwise exports have no GDAL unit tag. Their lst band is scaled to °C at ingestion.
    if unit and unit.lower() not in {"°c", "degc", "celsius", "c", "degree_celsius"}:
        raise HTTPException(409, "Unsupported LST unit. A Celsius composite is required.")
    transform, width, height = calculate_default_transform(src.crs, CRS, src.width, src.height, *src.bounds)
    if width * height > MAX_OUTPUT_PIXELS * 2 or min(width,height) < 1:
        raise HTTPException(409, "Unsupported raster dimensions.")
    bounds = transform_bounds(CRS, "EPSG:4326", *array_bounds(height,width,transform))
    return transform, dict(bounds=bounds, width=width, height=height, source_crs=str(src.crs),
                           crs=CRS, unit="°C", stops=STOPS, resampling="nearest")


def render(city, product):
    from app.services.observations import _select, _read
    _, key, (payload, _, _) = _select(city, product)
    with rasterio.open(_cache_dir() / f"{key}.tif") as src:
        transform, meta = layout(src)
        values = _read(src, payload)[0]["lst"]
        projected = np.full((meta["height"], meta["width"]), np.nan, dtype="float32")
        # Use exact inverse projection at each output pixel centre. GDAL's
        # approximate warp can select a neighbour at a mask or pixel boundary.
        inside = geometry_mask([transform_geom("EPSG:4326", CRS, payload["aoi"])],
                               projected.shape, transform, invert=True)
        inverse = Transformer.from_crs(CRS, src.crs, always_xy=True)
        for start in range(0, meta["height"], 128):
            r, c = np.nonzero(inside[start:start+128])
            r += start
            x, y = transform * (c + .5, r + .5)
            u, v = ~src.transform * inverse.transform(x, y)
            keep = (u >= 0) & (u < src.width) & (v >= 0) & (v < src.height)
            projected[r[keep], c[keep]] = values[v[keep].astype(int), u[keep].astype(int)]
    valid = np.isfinite(projected)
    if not valid.any():
        raise HTTPException(409, "No valid LST observations in this area.")
    rgba = np.zeros((4, *projected.shape), dtype="uint8")
    temperatures, colors = zip(*STOPS)
    for i, channel in enumerate(zip(*(bytes.fromhex(c[1:]) for c in colors))):
        rgba[i, valid] = np.rint(np.interp(projected[valid], temperatures, channel))
    rgba[3, valid] = 255
    with MemoryFile() as png:
        with png.open(driver="PNG", count=4, dtype="uint8", width=meta["width"],
                      height=meta["height"], transform=transform, crs=CRS) as dst:
            dst.write(rgba)
        return png.read()
