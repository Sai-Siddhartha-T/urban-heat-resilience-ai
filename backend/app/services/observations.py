"""Read-only observed heat analysis. No model state, imputation or network calls."""
import json
import hashlib
import os
from uuid import uuid4
from functools import lru_cache

import numpy as np
import rasterio
from fastapi import HTTPException
from pyproj import Geod
from rasterio.features import geometry_mask, shapes
from rasterio.warp import transform_geom, transform as transform_coordinates
from scipy import ndimage
from shapely.geometry import shape

from app.services.evidence import live_assets, verify_landsat_raster_observations
from app.services.landsat import _cache_dir, _map_layers


LIMITATIONS = [
    "Core experiment AOI only; not an authoritative municipal or ward assessment.",
    "Historical QA-masked median surface temperature, not live temperature or air temperature.",
    "30 m delivered grid; Landsat thermal native sampling is approximately 100 m.",
    "Hotspots are relative to the selected AOI median + 2°C, not a health-risk threshold or SUHII.",
    "Index associations are descriptive, spatially autocorrelated and do not establish causation.",
    "Unequal clear-sky sampling and overlapping composite periods limit temporal comparisons.",
]
BLOCKERS = {
    "prediction": "No model validated on spatially and temporally held-out observations for this AOI. Predictions and uncertainty are unavailable.",
    "explain": "No validated model for SHAP. Observed NDVI/NDBI associations are available below; they are not causal explanations.",
    "risk": "Observed surface-heat hazard is available. Co-located validated population, age, socioeconomic and access indicators are missing; risk is not classified.",
    "simulator": "Local cooling calibration and reviewed transferable parameters are missing. Existing demo SUHII coefficients cannot be applied to observed LST. Tree planting, parks, green/cool roofs, reflective pavements and green corridors require reviewed scenario inputs.",
    "optimizer": "Verified land availability, land-use compatibility, roof/road capacities, water availability and protected-area restrictions are missing. The existing OR-Tools solver cannot yet make feasible location recommendations.",
}


def verified_outline(city, payload):
    """Accept only the registered footprint, including cities whose centre lies outside it."""
    from shapely import normalize
    from app.services.boundaries import ROOT

    source = payload.get("outline_source")
    if not source or payload.get("city") != city:
        return False
    records = json.loads((ROOT / "outline-sources.json").read_text(encoding="utf8"))
    return source == records.get(city) and hashlib.sha256(
        normalize(shape(payload["aoi"])).wkb
    ).hexdigest() == source["sha256"]


@lru_cache(maxsize=128)
def _sidecar(path, modified_ns, size):
    """Cache parsed sidecars only until an atomic file replacement or update."""
    return json.loads(path.read_text(encoding="utf-8"))


def catalog(city):
    """Anchor cached temporal products to a validated city's exact observed AOI."""
    import re
    from app.services.india_regions import find_india_region, _load_india_products_index
    from shapely.geometry import Point
    region = find_india_region(city)
    products = {}
    outlines = {}
    indexed = _load_india_products_index().get(city.lower())
    anchors = [a for a in live_assets(city) if a['analysis_ready'] and a['payload'].get('cache') and a['payload'].get('aoi')]
    for asset in anchors:
        payload = asset['payload']
        products[payload['cache']['key']] = (payload, asset['id'], asset['provenance'])
    files = sorted(_cache_dir().glob('*.json'))
    for file in files:
        if not re.fullmatch(r'[0-9a-f]{64}', file.stem):
            continue
        try:
            stat = file.stat()
            payload = _sidecar(file, stat.st_mtime_ns, stat.st_size)
            if payload.get("city") and payload["city"] != city:
                continue
            key = payload.get('cache', {}).get('key')
            if key != file.stem or key in products:
                continue
            if region and payload.get("processing_level") == "L2SP" and (
                    payload.get("city") == city or (not payload.get("city") and key == indexed)) and payload.get("aoi"):
                if payload.get("outline_source"):
                    if verified_outline(city, payload) and verify_landsat_raster_observations(payload):
                        scale = payload["outline_source"]["scale"]
                        outlines[key] = (payload, key, {"source": payload.get("source"), "resolution": f"{scale} m"})
                    continue
                point = Point(region["lon"], region["lat"])
                if (payload.get("municipal_source") or {}).get("interior_point"):
                    from app.services.boundaries import ROOT
                    record = json.loads((ROOT / "municipal-sources.json").read_text()).get(city, {})
                    if record.get("interior_point") and payload["municipal_source"].get("sha256") == record["sha256"]:
                        point = Point(*record["interior_point"])
                if shape(payload["aoi"]).covers(point) and verify_landsat_raster_observations(payload):
                    products[key] = (payload,key,{"source":payload.get("source"),"resolution":"30 m"})
                continue
            anchor = next((a for a in anchors if payload.get('aoi') and shape(a['payload']['aoi']).equals(shape(payload['aoi']))
                           and a['payload'].get('processing_level') == payload.get('processing_level') == 'L2SP'), None)
            if anchor and verify_landsat_raster_observations(payload):
                products[key] = (payload, anchor['id'], payload.get('provenance', {}))
        except (ValueError, TypeError, AttributeError, OSError):
            continue
    products.update(outlines)
    if indexed in products and not anchors:
        return {indexed:products[indexed], **products}
    return products


def _select(city, product, products=None):
    if products is None:
        products = catalog(city)
    if not products:
        raise HTTPException(409, 'No validated cached Landsat observations exist for this city.')
    key = product or next(iter(products))
    if key not in products:
        raise HTTPException(404, 'Composite not found in this city and AOI.')
    chosen = products[key]
    chosen_geometry = shape(chosen[0]['aoi'])
    products = {k:v for k,v in products.items() if k == key or
                (bool(v[0].get("outline_source")) == bool(chosen[0].get("outline_source"))
                 and shape(v[0]['aoi']).equals(chosen_geometry))}
    return products, key, chosen


def _read(src, payload):
    aoi = transform_geom('EPSG:4326', src.crs, payload['aoi'])
    inside = geometry_mask([aoi], (src.height, src.width), src.transform, invert=True)
    bands = {name: src.read(i + 1, masked=True).astype(float).filled(np.nan)
             for i, name in enumerate(src.descriptions) if name in {'lst', 'ndvi', 'ndbi', 'observation_count'}}
    for values in bands.values():
        values[~inside] = np.nan
    return bands, inside


def _stats(values):
    valid = values[np.isfinite(values)]
    if not valid.size:
        return None
    return {"min": float(valid.min()), "max": float(valid.max()), "mean": float(valid.mean()),
            "median": float(np.median(valid)), "p90": float(np.percentile(valid, 90)), "count": int(valid.size)}


def persistence(products):
    """Reuse the temporal processor on non-overlapping shortest available windows."""
    from datetime import date
    from app.services.temporal import derive_spatial_products
    from app.services.landsat import _display_raster
    selected = []
    eligible = []
    for key, (payload, _, _) in products.items():
        period = payload.get('requested_period') or []
        if len(period) != 2:
            continue
        start, end = map(date.fromisoformat, period)
        with rasterio.open(_cache_dir() / f'{key}.tif') as src:
            if 'observation_count' not in src.descriptions:
                continue
        eligible.append(((end-start).days, start, end, key, payload))
    for _, start, end, key, payload in sorted(eligible, key=lambda p:(p[0],p[1])):
        if not any(start <= stop and end >= begin for begin, stop, *_ in selected):
            selected.append((start, end, key, payload))
    if len(selected) < 2:
        return {'status':'unavailable','reason':'At least two disjoint composites with per-pixel observation counts are required.'}
    selected.sort(key=lambda item:item[0])
    signature = '|'.join(f'{key}:{(_cache_dir() / (key+".tif")).stat().st_mtime_ns}' for _,_,key,_ in selected)
    path = _cache_dir() / ('persistence-' + hashlib.sha256(signature.encode()).hexdigest() + '.tif')
    entries = [{'status':'available','label':f'{start}_{end}','product':payload} for start,end,_,payload in selected]
    if not path.exists():
        temporary = path.with_suffix(f'.{uuid4().hex}.tmp')
        try:
            derive_spatial_products(entries, temporary)
            os.replace(temporary, path)
        except ValueError as exc:
            return {'status':'unavailable','reason':str(exc)}
        finally:
            temporary.unlink(missing_ok=True)
    with rasterio.open(path) as src:
        array = src.read(src.descriptions.index('hotspot_fraction')+1,masked=True).filled(np.nan)
        values = array[np.isfinite(array)]
    if not values.size:
        return {'status':'unavailable','reason':'No pixels meet the repeat sampling threshold.'}
    return {'status':'available','filename':path.name,'periods':[[str(a),str(b)] for a,b,_,_ in selected],
            'minimum_observations_per_period':2,'minimum_eligible_periods':2,
            'eligible_pixels':int(values.size),'mean_hotspot_fraction':float(values.mean()) if values.size else None,
            'method':'Shortest non-overlapping available composites; per-period median + 2°C; missing periods excluded.',
            'limitations':['Frequency conditional on sampled periods, not a continuous seasonal or annual frequency.'],
            'layer':{'id':'hotspot_fraction','name':'Observed hotspot persistence','unit':'fraction','raster':_display_raster(path,'hotspot_fraction')}}


def analyze(city, product=None, *, map_only=False):
    available = catalog(city)
    products, key, (payload, asset_id, provenance) = _select(city, product, available)
    outline = payload.get("outline_source")
    footprints = {}
    if map_only:
        for identifier, (item, _, _) in available.items():
            footprints.setdefault("outline" if item.get("outline_source") else "study", identifier)
    path = _cache_dir() / f'{key}.tif'
    with rasterio.open(path) as src:
        from app.services.lst_overlay import layout
        _, overlay = layout(src)
        bands, inside = _read(src, payload)
        lst = bands['lst']
        stats = _stats(lst)
        if not stats:
            raise HTTPException(409, 'No valid LST pixels inside the recorded AOI.')
        threshold = stats['median'] + 2.0
        hot = np.isfinite(lst) & (lst >= threshold)
        labels, count = ndimage.label(hot)
        # Use native pixel geometry for regions and geodesic area, never an assumed city area.
        features = []
        geod = Geod(ellps='WGS84')
        counts = np.bincount(labels.ravel())
        means = ndimage.mean(lst, labels, range(1, count + 1)) if count else []
        maxima = ndimage.maximum(lst, labels, range(1, count + 1)) if count else []
        for geom, identifier in shapes(labels.astype('int32'), mask=hot, transform=src.transform):
            identifier = int(identifier)
            geographic = transform_geom(src.crs, 'EPSG:4326', geom)
            polygon = shape(geographic)
            area = abs(geod.geometry_area_perimeter(polygon)[0]) / 1e6
            features.append({'type': 'Feature', 'geometry': geographic, 'properties': {
                'id': identifier, 'area_km2': area, 'pixels': int(counts[identifier]),
                'mean_c': float(means[identifier - 1]), 'max_c': float(maxima[identifier - 1]),
                'excess_above_median_c': float(means[identifier - 1] - stats['median']),
                'kind': 'observed', 'persistence': None,
                'environment': {} if map_only else {name:_stats(array[labels == identifier]) for name,array in bands.items() if name in ('ndvi','ndbi')},
                'explanation':'Observed spatial contrast. Index means describe this patch; they do not establish a causal cooling effect.'}})
        drivers = []
        for name in ('ndvi', 'ndbi'):
            if name not in bands:
                continue
            index = bands[name]
            valid = np.isfinite(lst) & np.isfinite(index) & (index >= -1) & (index <= 1)
            x, y = index[valid], lst[valid]
            correlation = float(np.corrcoef(x, y)[0, 1]) if len(x) >= 3 and np.std(x) > 0 and np.std(y) > 0 else None
            drivers.append({'indicator': name, 'paired_pixels': int(valid.sum()), 'pearson_r': correlation,
                            'hotspot_mean': float(index[valid & hot].mean()) if (valid & hot).any() else None,
                            'other_mean': float(index[valid & ~hot].mean()) if (valid & ~hot).any() else None})
        histogram, edges = np.histogram(lst[np.isfinite(lst)], bins=12)
    history = []
    for identifier, (p, _, _) in products.items():
        with rasterio.open(_cache_dir() / f'{identifier}.tif') as src:
            b, mask = _read(src, p)
            summary = _stats(b['lst'])
        history.append({'id': identifier, 'period': p.get('requested_period'), 'statistics': summary,
                        'coverage_pct': 100 * summary['count'] / int(mask.sum()) if summary and mask.any() else None})
    latest = payload.get('latest_valid_acquisition')
    if isinstance(latest, dict):
        latest = latest.get('acquisition_date')
    repeat = persistence(products)
    from app.services.study import context
    study = context(city,key,payload,threshold) if not map_only and not outline and city in {"Delhi","Ahmedabad","Hyderabad"} else None
    blockers = BLOCKERS.copy()
    if study:
        blockers.pop('risk')
        if study['model']:
            blockers.pop('prediction')
            blockers.pop('explain')
    return {'city': city, 'kind': 'observed', 'product_id': key, 'asset_id': asset_id,
            'outline_source': outline, 'footprints': footprints,
            'municipal_source': payload.get("municipal_source"),
            'scope': 'Published local body outline' if outline else 'Municipal ward union' if payload.get("municipal_source") else 'Recorded core experiment AOI', 'aoi': payload['aoi'],
            'period': payload.get('requested_period'), 'latest_valid_acquisition': latest,
            'scene_count': payload.get('scene_count'), 'provenance': provenance,
            'methodology': {'hotspot': 'LST >= selected AOI valid-pixel median + 2°C; four-neighbour connected native-grid pixels.',
                            'statistics': 'Unweighted valid native-grid pixel statistics inside recorded AOI; NoData excluded.',
                            'persistence': repeat.get('method', repeat.get('reason')),
                            'drivers': 'Pearson correlation of co-located valid native-grid pixels; descriptive only.'},
            'lst_overlay': overlay, 'statistics': stats, 'coverage_pct': 100 * stats['count'] / int(inside.sum()),
            'histogram': [{'low': float(edges[i]), 'high': float(edges[i+1]), 'count': int(n)} for i, n in enumerate(histogram)],
            'hotspots': {'type': 'FeatureCollection', 'features': sorted(features, key=lambda f: f['properties']['max_c'], reverse=True)},
            'hotspot_threshold_c': threshold, 'hotspot_area_km2': sum(f['properties']['area_km2'] for f in features),
            'drivers': drivers, 'history': sorted(history, key=lambda h: h['period'] or []), 'persistence': repeat,
            'layers': [l for l in _map_layers(path) if l['id'] != 'suhii'] + ([repeat.pop('layer')] if 'layer' in repeat else []),
            'study': study, 'blockers': blockers, 'limitations': LIMITATIONS if not outline else [
                "Published local body outline. Current ward boundaries unverified.",
                LIMITATIONS[1], f"{outline['scale']} m delivered grid; thermal sampling approximately 100 m.",
                *LIMITATIONS[3:]]}


def inspect(city, product, latitude, longitude):
    _, key, (payload, _, _) = _select(city, product)
    from shapely.geometry import Point
    if not shape(payload['aoi']).covers(Point(longitude, latitude)):
        raise HTTPException(422, 'Location is outside the recorded AOI.')
    with rasterio.open(_cache_dir() / f'{key}.tif') as src:
        x, y = transform_coordinates('EPSG:4326', src.crs, [longitude], [latitude])
        row, col = src.index(x[0], y[0])
        if not (0 <= row < src.height and 0 <= col < src.width):
            raise HTTPException(422, 'Location is outside the raster.')
        values = {}
        for i, name in enumerate(src.descriptions, 1):
            if name not in {'lst', 'ndvi', 'ndbi', 'observation_count'}:
                continue
            cell = src.read(i, window=((row, row+1), (col, col+1)), masked=True)[0, 0]
            values[name] = None if np.ma.is_masked(cell) or not np.isfinite(cell) else float(cell)
    return {'product_id': key, 'latitude': latitude, 'longitude': longitude, 'kind': 'observed', 'values': values,
            'status': 'available' if values.get('lst') is not None else 'nodata'}
