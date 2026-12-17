import numpy as np
import pytest
import rasterio
from fastapi.testclient import TestClient
from rasterio.io import MemoryFile
from rasterio.transform import from_origin

from app.db import init_db
from app.main import app
from app.services.landsat import (
    QA_RADSAT_USED_BANDS,
    _display_raster,
    _latest_valid_scene,
    _write_geotiff,
    landsat_valid_mask,
    scale_landsat_bands,
)


def test_latest_valid_scene_skips_newer_scenes_without_coverage():
    scenes = [
        {"scene_id": "older-valid", "acquisition_date": "2026-10-13", "valid_coverage_pct": 57.4},
        {"scene_id": "newer-empty", "acquisition_date": "2026-10-30", "valid_coverage_pct": 0},
    ]

    assert _latest_valid_scene(scenes) == scenes[0]


def test_qa_mask_excludes_cloud_fill_shadow_snow_saturation_and_high_st_uncertainty():
    qa_pixel = np.array([0, 1, 2, 4, 8, 16, 32, 0, 0], dtype=np.uint16)
    qa_radsat = np.array(
        [0, 0, 0, 0, 0, 0, 0, QA_RADSAT_USED_BANDS, 1],
        dtype=np.uint16,
    )
    st_qa = np.array([100, 100, 100, 100, 100, 100, 100, 100, 100], dtype=np.uint16)
    st_b10 = np.array([42000] * 9, dtype=np.uint16)
    st_qa[-1] = 201

    valid = landsat_valid_mask(qa_pixel, qa_radsat, st_qa, st_b10, max_st_qa_k=2)

    assert valid.tolist() == [True, False, False, False, False, False, False, False, False]


def test_radsat_only_masks_bands_used_by_lst_ndvi_and_ndbi():
    valid = landsat_valid_mask(
        np.array([0, 0], dtype=np.uint16),
        np.array([1, 1 << 2], dtype=np.uint16),
        np.array([100, 100], dtype=np.uint16),
        np.array([42000, 42000], dtype=np.uint16),
    )
    assert valid.tolist() == [True, False]


def test_landsat_scaling_computes_lst_ndvi_ndbi_and_preserves_invalid_pixels():
    result = scale_landsat_bands(
        np.array([42000, 42000]),
        np.array([10000, 10000]),
        np.array([20000, 20000]),
        np.array([30000, 30000]),
        np.array([True, False]),
    )

    assert result["lst"][0] == pytest.approx(42000 * 0.00341802 + 149 - 273.15)
    assert result["ndvi"][0] == pytest.approx(0.275 / 0.425)
    assert result["ndbi"][0] == pytest.approx(0.275 / 0.975)
    assert all(np.isnan(result[name][1]) for name in ("lst", "ndvi", "ndbi"))


def test_geotiff_processing_keeps_nodata_and_georeferencing(tmp_path):
    profile = {
        "driver": "GTiff",
        "height": 2,
        "width": 2,
        "count": 4,
        "dtype": "float32",
        "crs": "EPSG:32643",
        "transform": from_origin(270000, 2600000, 30, 30),
        "nodata": -9999,
    }
    with MemoryFile() as memory_file:
        with memory_file.open(**profile) as raster:
            for index, name in enumerate(("lst", "ndvi", "ndbi"), start=1):
                raster.set_band_description(index, name)
                raster.write(
                    np.array([[30 + index, -9999], [32 + index, 33 + index]], dtype=np.float32),
                    index,
                )
            raster.set_band_description(4, "valid_mask")
            raster.write(np.ones((2, 2), dtype=np.float32), 4)
        output = tmp_path / "landsat.tif"
        metadata = _write_geotiff(memory_file.read(), output)
        grid = _display_raster(output, "lst")

    with rasterio.open(output) as raster:
        values = raster.read(1, masked=True)
        assert raster.crs.to_string() == "EPSG:32643"
        assert tuple(round(abs(value)) for value in (raster.transform.a, raster.transform.e)) == (30, 30)
        assert values.mask[0, 1]
    assert metadata["shape"] == [2, 2]
    assert metadata["band_names"] == ["lst", "ndvi", "ndbi"]
    assert grid["crs"] == "EPSG:4326"
    assert grid["shape"] == [64, 64]
    assert any(value is None for row in grid["values"] for value in row)


def test_geotiff_explicit_valid_band_masks_zero_encoded_pixels(tmp_path):
    profile = {
        "driver": "GTiff",
        "height": 2,
        "width": 2,
        "count": 4,
        "dtype": "float32",
        "crs": "EPSG:32643",
        "transform": from_origin(270000, 2600000, 30, 30),
        "nodata": -9999,
    }
    with MemoryFile() as memory_file:
        with memory_file.open(**profile) as raster:
            for index, name in enumerate(("lst", "ndvi", "ndbi"), start=1):
                raster.set_band_description(index, name)
                raster.write(np.full((2, 2), 30 + index, dtype=np.float32), index)
            raster.write(np.array([[0, 1], [1, 1]], dtype=np.float32), 4)
            raster.set_band_description(4, "valid_mask")
        output = tmp_path / "masked-zero.tif"
        _write_geotiff(memory_file.read(), output)

    with rasterio.open(output) as raster:
        lst = raster.read(1, masked=True)
        assert raster.count == 3
        assert lst.mask[0, 0]
        assert float(lst.min()) == pytest.approx(31)


def test_earth_engine_ingestion_persists_raster_layers_and_download_route(monkeypatch, tmp_path):
    init_db()
    cache_key = "a" * 64
    monkeypatch.setenv("LANDSAT_CACHE_DIR", str(tmp_path))
    with rasterio.open(
        tmp_path / f"{cache_key}.tif",
        "w",
        driver="GTiff",
        height=2,
        width=2,
        count=3,
        dtype="float32",
        crs="EPSG:32643",
        transform=from_origin(270000, 2600000, 30, 30),
        nodata=-9999,
    ) as raster:
        for index, band in enumerate(("lst", "ndvi", "ndbi"), start=1):
            raster.set_band_description(index, band)
            raster.write(np.full((2, 2), 30 + index, dtype=np.float32), index)

    display_grid = {
        "crs": "EPSG:4326",
        "transform": [0.01, 0, 72.5, 0, -0.01, 23.1],
        "shape": [2, 2],
        "values": [[38.1, None], [39.2, 40.3]],
        "bounds": [72.5, 23.08, 72.52, 23.1],
    }
    expected = {
        "source": "Landsat 8/9 Collection 2 Level-2",
        "synthetic": False,
        "status": "processed",
        "scene_count": 1,
        "scenes": [{
            "scene_id": "LC09_TEST",
            "satellite": "LANDSAT_9",
            "acquisition_date": "2026-10-30T00:00:00+00:00",
            "processing_level": "L2SP",
            "cloud_cover_pct": 15.57,
            "valid_coverage_pct": 72.1,
            "processing_status": "included",
            "source": "USGS Landsat Collection 2 Level-2 via Google Earth Engine",
        }],
        "metadata": {
            "source": "Landsat 8/9 Collection 2 Level-2",
            "synthetic": False,
            "status": "processed",
            "kind": "observed",
            "acquisition_dates": ["2026-10-30T00:00:00+00:00"],
            "resolution_m": 30,
            "processing": "QA filtered, scaled Landsat Level-2 scene",
            "quality": "72.1% valid pixels after QA",
            "coverage": "72% of AOI",
        },
        "cache": {"hit": False, "key": cache_key},
        "raster": {
            "crs": "EPSG:32643",
            "transform": [30, 0, 270000, 0, -30, 2600000],
            "shape": [2, 2],
            "bounds": [270000, 2599940, 270060, 2600000],
            "resolution_m": [30, 30],
            "band_names": ["lst", "ndvi", "ndbi"],
            "nodata": -9999,
            "pixel_count": 4,
        },
        "layers": [{
            "id": "lst",
            "name": "Observed Landsat land-surface temperature",
            "variable": "lst",
            "kind": "observed",
            "unit": "°C",
            "raster": display_grid,
        }],
    }
    monkeypatch.setattr("app.routes.data.sources.process_landsat", lambda *args, **kwargs: expected)

    request = {
        "city": "Ahmedabad",
        "source": "earth_engine",
        "boundary": {
            "type": "Polygon",
            "coordinates": [[[72.5, 23.0], [72.6, 23.0], [72.6, 23.1], [72.5, 23.1], [72.5, 23.0]]],
        },
        "start_date": "2025-01-01",
        "end_date": "2026-11-10",
        "cloud_cover_max_pct": 100,
        "st_qa_max_k": 2,
    }
    with TestClient(app) as client:
        ingested = client.post("/api/data/ingest", json=request)
        layers = client.get("/api/data/layers?city=Ahmedabad")
        if ingested.status_code == 200:
            asset_id = ingested.json()["asset_id"]
            download = client.get(
                f"/api/data/assets/{asset_id}/rasters/lst?city=Ahmedabad"
            )
        else:
            download = None

    assert ingested.status_code == 200
    assert ingested.json()["synthetic"] is False
    assert ingested.json()["scenes"][0]["scene_id"] == "LC09_TEST"
    assert layers.status_code == 200
    lst_layer = next(layer for layer in layers.json()["layers"] if layer["id"] == "lst")
    assert lst_layer["status"] == "available"
    assert lst_layer["kind"] == "observed"
    assert lst_layer["observation_time"] == ["2026-10-30T00:00:00+00:00"]
    assert download is not None and download.status_code == 200
    assert download.headers["content-type"] == "image/tiff"
