import pytest
from fastapi import HTTPException
from app.services import survey
from app.services.ward_reference import roster
from app.db import init_db


def test_directory():
    for city,n in [('Delhi',250),('Ahmedabad',48),('Hyderabad',150)]:
        rows=roster(city)['records']
        assert [r['number'] for r in rows]==list(range(1,n+1))
        assert all(r['name'].strip() for r in rows)
    assert sum(r['population'] for r in roster('Delhi')['records'])==16419787


def test_review_lifecycle(monkeypatch):
    init_db()
    from app.services import observed_workflow
    def sample(city,product):
        return dict(city=city,period=[],scope='test',scene_count=1,coverage_pct=100,statistics={},drivers=[],
            hotspot_threshold_c=35,hotspot_area_km2=1,methodology={},blockers={},hotspots={'features':[]},
            persistence={},product_id=product,asset_id='fixture',provenance={},limitations=[],
            study={'sites':[dict(id='a',mean=40,older=1),dict(id='b',mean=39,older=5)]})
    monkeypatch.setattr(observed_workflow,'analyze',sample)
    plan=survey.Plan(city='Delhi',product='f'*64,slots=1,cooling=1)
    r=survey.create(plan)
    assert r['proposal']['selected'][0]['id']=='b'
    edit=survey.Decision(decision='modify',expected_revision=0,changes=plan.model_copy(update={'excluded':['b']}))
    revised=survey.decide(r['id'],edit)
    assert revised['proposal']['older']==1
    with pytest.raises(HTTPException) as e:
        survey.decide(r['id'],edit)
    assert e.value.status_code==409
    survey.decide(r['id'],survey.Decision(decision='approve',expected_revision=1))
    saved=survey.latest(plan.city,plan.product)
    assert saved['status']=='approved' and len(saved['history'])==3
    with pytest.raises(HTTPException):
        survey.decide(r['id'],survey.Decision(decision='reject',expected_revision=2))
    r=survey.create(plan)
    assert survey.decide(r['id'],survey.Decision(decision='reject',expected_revision=0))['status']=='rejected'


@pytest.mark.asyncio
async def test_hotspot_intent_does_not_route_to_wards():
    from app.services.assistant_graph import route
    result=await route(dict(question="Which areas are unusually warm?",provider="nugen",labels={"hotspots":["hotspot"]}))
    assert result=={"topic":"hotspots","used":"local"}
