import hashlib
from datetime import datetime
import pytest
from fastapi.testclient import TestClient
from app.main import app
from app.services import india_regions as ir, jobs, approvals
from app.services.city_evidence import rank, boundary
from app.routes import agents

def test_ranking():
    def run(values):
        return rank([dict(apparent_temperature_c=x) for x in values])
    d=run([20.7,19.7,20.4,20.70,20.5,None,float('nan')])
    assert [v["rank"] for v in d]==[1,1,3,4,5,None,None]
    assert [v["above_mean"] for v in d]==[True,True,True,False,False,False,False]
    assert [v["rank"] for v in run([20.701,20.704])]==[1,2]
    assert not run([None])[0]["is_hotspot"]
    assert not run([3,3])[0]["above_mean"]

@pytest.fixture
def api(tmp_path,monkeypatch):
    for m,n in [(jobs,"jobs"),(approvals,"approvals")]:
        monkeypatch.setattr(m,"_STORE_PATH",tmp_path/(n+".json"))
    monkeypatch.setattr(ir,"_CITY_CACHE",{})
    monkeypatch.setattr(ir,"_fetch_openaq_nearby",lambda *a:{})
    monkeypatch.setattr(ir,"_fetch_open_meteo_with_retry",lambda *a,**kw:([{"current":{"apparent_temperature":v,"temperature_2m":22,"time":"2020-01-01T00:00"}} for v in [20.7,19.7,20.4,20.7,20.5]],None))
    with TestClient(app) as client:
        yield client

def test_consistency(api):
    w=api.get("/api/india/city?city=Ahmedabad").json()
    a=w["assessment"]
    assert "Core, Ahmedabad East" in a["headline"]
    assert "West" in a["headline"] and "South" not in a["headline"]
    assert "unavailable" in a["evidence"][2]
    assert "2020" in a["evidence"][3]
    assert "No ward allocation" in a["evidence"][4]
    assert "no solver" in a["method"]
    chat=api.post("/api/india/city/ask",json={"city":"Ahmedabad","question":"Which hotspots need cooling?"}).json()
    assert chat["assessment"]==a
    for action in ["hot","plan","report"]:
        body=dict(city="Ahmedabad",action=action,request_id="test")
        j=api.post("/api/agents/city-task",json=body).json()
        result=api.get("/api/jobs/"+j["id"]).json()["outputs"]
        assert result["assessment_id"]==a["id"]
        if action=="plan":
            review=api.get("/api/approvals").json()["approvals"][0]
            assert review["evidence"]["assessment"]==a and "No ward" in review["summary"]
    assert api.post("/api/agents/city-task",json=body).json()["id"]==j["id"]
    text=api.get("/api/agents/city-report/"+j["id"]).json()["text"]
    assert hashlib.sha256(text.encode()).hexdigest()==result["digest"]
    assert a["headline"] in text

def test_failure(api,monkeypatch):
    monkeypatch.setattr(agents,"save",lambda *args:None)
    body=dict(city="Ahmedabad",action="report",request_id="failed")
    j=api.post("/api/agents/city-task",json=body).json()
    assert jobs.get_job(j["id"])["status"]=="failed"
    assert api.get("/api/agents/city-report/"+j["id"]).status_code==404
    assert api.post("/api/agents/city-task",json=body).json()["id"]!=j["id"]
