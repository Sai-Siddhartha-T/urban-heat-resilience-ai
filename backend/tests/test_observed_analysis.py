"""Observed analysis uses real raster arithmetic; fixtures are explicitly test-only."""
import json

import numpy as np
import pytest
import rasterio
from fastapi import HTTPException
from fastapi.testclient import TestClient
from rasterio.transform import from_origin

from app.db import init_db, save_asset
from app.main import app
from app.provenance import provenance
from app.services import evidence, observations


@pytest.fixture
def raster_asset(tmp_path, monkeypatch):
    monkeypatch.setenv('LANDSAT_CACHE_DIR', str(tmp_path))
    key = 'a' * 64
    path = tmp_path / f'{key}.tif'
    values = np.array([[30, 30, 40], [30, -9999, 40], [30, 30, 30]], dtype='float32')
    with rasterio.open(path, 'w', driver='GTiff', height=3, width=3, count=3, dtype='float32',
                       crs='EPSG:4326', transform=from_origin(72, 23, .001, .001), nodata=-9999) as dst:
        for i, (name, array) in enumerate([('lst', values), ('ndvi', np.where(values == -9999, -9999, (40-values)/20)),
                                            ('ndbi', np.where(values == -9999, -9999, (values-30)/20))], 1):
            dst.write(array, i); dst.set_band_description(i, name)
    payload = {'cache': {'key': key}, 'metadata': {'acquisition_dates': ['2025-05-01'], 'synthetic': False},
               'aoi': {'type': 'Polygon', 'coordinates': [[[72, 22.997], [72.003, 22.997], [72.003, 23], [72, 23], [72, 22.997]]]},
               'requested_period': ['2025-05-01', '2025-05-31'], 'processing_level': 'L2SP',
               'latest_valid_acquisition': {'acquisition_date': '2025-05-01', 'scene_id': 'test-only'}}
    init_db()
    meta = provenance(source='Test-only Landsat fixture', category='satellite', city='Ahmedabad', observation_time='2025-05-01', units={'lst': '°C'})
    identifier = save_asset('satellite', payload, meta)
    return identifier, payload, path


def test_native_hotspot_statistics_and_nodata(raster_asset):
    identifier, payload, _ = raster_asset
    result = observations.analyze('Ahmedabad', payload['cache']['key'])
    assert result['asset_id'] == identifier
    assert result['latest_valid_acquisition'] == '2025-05-01'
    assert result['statistics']['count'] == 8
    assert result['statistics']['mean'] == 32.5
    assert result['coverage_pct'] == pytest.approx(800/9)
    assert result['hotspot_threshold_c'] == 32
    assert len(result['hotspots']['features']) == 1
    assert result['hotspots']['features'][0]['properties']['pixels'] == 2
    assert result['hotspot_area_km2'] > 0
    assert result['drivers'][0]['pearson_r'] == pytest.approx(-1)
    masked = observations.inspect('Ahmedabad', payload['cache']['key'], 22.9985, 72.0015)
    assert masked['status'] == 'nodata' and masked['values']['lst'] is None
    with pytest.raises(HTTPException) as exc:
        observations.inspect('Ahmedabad', payload['cache']['key'], 20, 70)
    assert exc.value.status_code == 422


def test_all_evidence_views_revalidate_missing_raster(raster_asset):
    identifier, payload, path = raster_asset
    listed = next(a for a in evidence.live_asset_summaries('Ahmedabad') if a['id'] == identifier)
    assert listed['analysis_ready'] is True  # Persisted false is not authoritative.
    assert evidence.get_asset(identifier, 'Ahmedabad')['analysis_ready'] is True
    path.unlink()
    assert not evidence.get_asset(identifier, 'Ahmedabad')['analysis_ready']
    assert not next(a for a in evidence.live_asset_summaries('Ahmedabad') if a['id'] == identifier)['analysis_ready']
    assert not evidence.verify_landsat_raster_observations(payload)


def test_cached_period_matching_uses_geometry_not_ring_order(raster_asset, tmp_path):
    import shutil
    _, payload, path = raster_asset
    other = json.loads(json.dumps(payload))
    other['cache']['key'] = 'b' * 64
    other['aoi']['coordinates'][0].reverse()
    (tmp_path / ('b'*64 + '.json')).write_text(json.dumps(other))
    shutil.copyfile(path, tmp_path / ('b'*64 + '.tif'))
    assert 'b'*64 in observations.catalog('Ahmedabad')
    assert not observations.catalog('Hyderabad')


def test_observed_api_never_needs_demo_model(raster_asset, monkeypatch):
    _, payload, _ = raster_asset
    monkeypatch.setenv('HEATWISE_DEMO_MODE', '0')
    key = payload['cache']['key']
    with TestClient(app) as client:
        result = client.get(f'/api/observations?city=Ahmedabad&product={key}')
        assert result.status_code == 200
        assert result.json()['kind'] == 'observed'
        assert client.get(f'/api/observations?city=Hyderabad&product={key}').status_code == 409
        assert client.get('/api/observations?city=Ahmedabad&product=../../secret').status_code == 404
        assert client.get(f'/api/observations/point?city=Ahmedabad&product={key}&latitude=22.9995&longitude=72.0025').json()['values']['lst'] == 40


def test_default_cache_is_backend_data(monkeypatch):
    from pathlib import Path
    from app.services.landsat import _cache_dir
    monkeypatch.delenv('LANDSAT_CACHE_DIR', raising=False)
    monkeypatch.delenv('HEATWISE_DATA_DIR', raising=False)
    assert _cache_dir() == Path(__file__).resolve().parents[1] / 'data' / 'landsat'


def test_ingestion_connection_error_identifies_host_without_secrets(monkeypatch):
    import httpx

    async def unavailable(*args, **kwargs):
        raise httpx.ConnectError('getaddrinfo failed', request=httpx.Request('GET', 'https://weather.example/test?token=secret'))

    monkeypatch.setattr('app.routes.data.sources.weather', unavailable)
    with TestClient(app) as client:
        response = client.post('/api/data/ingest', json={'city': 'Ahmedabad', 'source': 'weather'})
    assert response.status_code == 502
    assert response.json()['upstream_host'] == 'weather.example'
    assert 'Cached observations remain available' in response.json()['detail']
    assert 'secret' not in response.text


def test_leaflet_png_matches_cached_mask_and_scale(raster_asset):
    from rasterio.io import MemoryFile
    from app.services.lst_overlay import STOPS
    _, payload, path = raster_asset
    key = payload["cache"]["key"]
    with TestClient(app) as client:
        params = {"city":"Ahmedabad","product":key}
        meta = client.get("/api/india/city/observations",params=params).json()["landsat"]["lst_overlay"]
        assert meta["crs"]=="EPSG:3857" and meta["source_crs"]=="EPSG:4326"
        assert meta["unit"]=="°C" and meta["bounds"]==pytest.approx([72,22.997,72.003,23],abs=.00025)
        png = client.get("/api/india/city/raster.png",params=params)
        assert png.status_code==200 and png.headers["content-type"]=="image/png"
        assert client.get("/api/observations/lst.png",params=params).content==png.content
        with MemoryFile(png.content) as f, f.open() as src:
            data=src.read()
            assert data.shape==(4,meta["height"],meta["width"])
            assert data[3,1,1]==0 and data[3,0,0]==255
            assert bytes(data[:3,0,0]).hex()==dict(STOPS)[30][1:]
            assert bytes(data[:3,0,2]).hex()==dict(STOPS)[40][1:]
        assert client.get("/api/india/city/raster.png",params={**params,"product":"b"*64}).status_code==404
        path.unlink()
        assert client.get("/api/india/city/raster.png",params=params).status_code==409
