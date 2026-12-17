"""Regression coverage for reviewed boundaries and the existing temporal contract."""
import pytest
from app.schemas import AreaRequest
from app.services.boundaries import boundary_approved
from app.services.state import real_dataset_ready


def test_unverified_boundary_cannot_authorize_analysis():
    assert not boundary_approved('ahmedabad-municipal-candidate', 'invented')
    assert not boundary_approved(None, None)
    assert not real_dataset_ready({'metadata': {'analysis_ready': True, 'synthetic': False}})


def test_candidate_metadata_cannot_bypass_analysis_gate():
    from fastapi import HTTPException
    from app.services.state import analyze
    data = {'metadata': {'analysis_ready': True, 'synthetic': False,
            'source': 'Landsat', 'acquisition_date': '2025-03-01',
            'rural_method': 'unreviewed', 'crs': 'EPSG:4326',
            'boundary_id': 'ahmedabad-municipal-candidate', 'boundary_version': 'unknown'},
            'features': [{'properties': {'lst': 40.0, 'rural_reference': 33.0}}]}
    assert not real_dataset_ready(data)
    with pytest.raises(HTTPException) as error:
        analyze(data)
    assert error.value.status_code == 409


def test_temporal_contract_accepts_multiyear_and_rejects_over_limit():
    AreaRequest(start_date='2024-01-01', end_date='2025-02-01')
    with pytest.raises(ValueError):
        AreaRequest(start_date='2020-01-01', end_date='2025-02-01')


def test_suhii_stays_disabled_before_network_access():
    from app.services.boundaries import boundary_registry
    from app.services.landsat import process_landsat
    geometry = next(b['geometry'] for b in boundary_registry() if b['kind'] == 'test_area')
    with pytest.raises(ValueError, match='disabled pending'):
        process_landsat(geometry, '2025-01-01', '2025-01-31', rural_boundary=geometry)


def test_invalid_temporal_dates_cannot_become_row_order():
    import pandas as pd
    from app.services.features import temporal_split
    with pytest.raises(ValueError, match='valid observation timestamps'):
        temporal_split(pd.DataFrame({'acquired_at': ['2023-001-15'] * 20}), n_splits=3)


def test_temporal_partitions_keep_acquisitions_together_and_holdout_separate():
    import pandas as pd
    from app.services.features import temporal_split
    frame = pd.DataFrame({'acquired_at': [f'2025-0{m}-01' for m in range(1, 7) for _ in range(5)]})
    split = temporal_split(frame, n_splits=3)
    assert not set(split.val_indices) & set(split.test_indices)
    assert not set(split.train_indices) & set(split.test_indices)
    for fold in split:
        train, val = fold
        assert frame.iloc[train].acquired_at.max() < frame.iloc[val].acquired_at.min()
