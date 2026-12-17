"""Calendar-window orchestration of real Landsat retrieval, with explicit missing periods."""
from datetime import date, timedelta
from app.services.landsat import process_landsat


def derive_spatial_products(products, output_path, minimum_observations=2, threshold_c=2.0):
    """Equal-period hotspot frequency on aligned grids, conditional on adequate sampling.

    Anomalies are relative to each period's AOI spatial median, not climate normals.
    """
    import numpy as np
    import rasterio
    from app.services.landsat import _cache_dir, RASTER_NODATA
    anomalies, eligible = [], []
    profile = None
    labels = []
    for entry in products:
        if entry["status"] != "available":
            continue
        path = _cache_dir() / (entry["product"]["cache"]["key"] + ".tif")
        with rasterio.open(path) as src:
            if profile is not None and any(src.profile[k] != profile[k] for k in ("crs", "transform", "width", "height")):
                raise ValueError("Temporal rasters must have exactly aligned grids.")
            profile = src.profile.copy()
            lst = src.read(src.descriptions.index("lst") + 1, masked=True).filled(np.nan)
            count = src.read(src.descriptions.index("observation_count") + 1, masked=True).filled(0)
            valid = np.isfinite(lst) & (count >= minimum_observations)
            anomaly = np.full(lst.shape, np.nan, dtype="float32")
            if valid.any():
                anomaly[valid] = lst[valid] - np.median(lst[valid])
            anomalies.append(anomaly)
            eligible.append(valid)
            labels.append(entry["label"])
    if not anomalies:
        return {"status": "missing", "reason": "No available composites."}
    denominator = np.sum(eligible, axis=0)
    numerator = np.sum(np.asarray(anomalies) >= threshold_c, axis=0)
    persistence = np.full(denominator.shape, np.nan, dtype="float32")
    np.divide(numerator, denominator, out=persistence, where=denominator >= 2)
    arrays = anomalies + [denominator.astype("float32"), persistence]
    names = [f"{label}_spatial_anomaly_c" for label in labels] + ["eligible_period_count", "hotspot_fraction"]
    profile.update(count=len(arrays), dtype="float32", nodata=RASTER_NODATA)
    with rasterio.open(output_path, "w", **profile) as dst:
        for i, (array, name) in enumerate(zip(arrays, names), 1):
            dst.write(np.where(np.isfinite(array), array, RASTER_NODATA), i)
            dst.set_band_description(i, name)
    return {"status": "available", "path": str(output_path), "periods": labels,
            "minimum_observations": minimum_observations, "hotspot_threshold_c": threshold_c,
            "minimum_eligible_periods": 2, "reference": "within-period AOI spatial median",
            "limitations": ["Conditional on observed periods; missing periods are excluded, never counted as cool.",
                             "This is a spatial contrast, not a climate-normal anomaly or SUHII."]}


def periods(start, end, frequency):
    first, last = date.fromisoformat(start), date.fromisoformat(end)
    if first > last:
        raise ValueError("Start must precede end.")
    if frequency not in {"monthly", "seasonal"}:
        raise ValueError("Frequency must be monthly or seasonal.")
    cursor = first
    while cursor <= last:
        if frequency == "monthly":
            stop = date(cursor.year + (cursor.month == 12), cursor.month % 12 + 1, 1)
            label = cursor.strftime("%Y-%m")
        else:
            month = cursor.month
            if month in (12, 1, 2):
                year = cursor.year + (month == 12)
                stop, label = date(year, 3, 1), f"{year}-winter"
            elif month <= 5:
                stop, label = date(cursor.year, 6, 1), f"{cursor.year}-summer"
            elif month <= 9:
                stop, label = date(cursor.year, 10, 1), f"{cursor.year}-monsoon"
            else:
                stop, label = date(cursor.year, 12, 1), f"{cursor.year}-post-monsoon"
        yield label, cursor.isoformat(), min(last, stop - timedelta(days=1)).isoformat()
        cursor = stop


def process_temporal(boundary, start, end, frequency="monthly", **options):
    products = []
    for label, begin, finish in periods(start, end, frequency):
        try:
            product = process_landsat(boundary, begin, finish, **options)
            products.append({"label": label, "status": "available", "product": product})
        except ValueError as exc:
            if not str(exc).startswith(("No L2SP", "No valid Landsat")):
                raise
            products.append({"label": label, "status": "missing", "period": [begin, finish], "reason": str(exc)})
    return {"frequency": frequency, "products": products, "is_live_temperature": False,
            "limitations": ["Uneven clear-sky sampling can bias seasonal comparisons.",
                             "Clipped date windows may represent partial seasons."]}
