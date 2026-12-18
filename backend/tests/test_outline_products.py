"""Outline-only acquisitions must never become ward products or replace defaults."""
import hashlib
import json
from pathlib import Path

import pytest
from shapely import normalize
from shapely.geometry import box, mapping

from app.services import observations
from app.services.boundaries import ROOT


def test_registered_outlines_are_separate():
    outlines = json.loads((ROOT / 'outline-sources.json').read_text())
    wards = json.loads((ROOT / 'municipal-sources.json').read_text())
    assert not set(outlines).intersection(wards)
    for city, item in outlines.items():
        assert item['url'].startswith('https://prodgis.sbmurban.org/')
        assert item['scale'] == (60 if city == 'Delhi' else 30)
        assert len(item['sha256']) == 64


def test_outline_digest_and_city(monkeypatch, tmp_path):
    from app.services import boundaries
    monkeypatch.setattr(boundaries,'ROOT',tmp_path)
    poly = box(72,22,73,23)
    source = {'sha256':hashlib.sha256(normalize(poly).wkb).hexdigest()}
    (tmp_path/'outline-sources.json').write_text(json.dumps({'Ahmedabad':source}))
    payload = dict(city='Ahmedabad', aoi=mapping(poly),outline_source=source)
    assert observations.verified_outline('Ahmedabad',payload)
    assert not observations.verified_outline('Delhi',payload)
    assert not observations.verified_outline('Ahmedabad',dict(payload,aoi=mapping(box(0,0,1,1))))


def test_distinct_extents_do_not_mix_history():
    poly=mapping(box(0,0,1,1))
    items={'original':({'aoi':poly},None,None),
           'other':({'aoi':poly,'outline_source':{'scale':30}},None,None)}
    assert list(observations._select('city',None,items)[0]) == ['original']
    assert list(observations._select('city','other',items)[0]) == ['other']
