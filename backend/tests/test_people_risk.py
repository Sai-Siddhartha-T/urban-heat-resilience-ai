from datetime import datetime, timedelta
import pytest
from app.services import people_risk as risk

now = datetime(2026, 5, 10, 12)


def sample(t):
    return dict(
        current=dict(time=now.isoformat()),
        hourly_units={"apparent_temperature": "°C"},
        hourly=dict(
            time=[
                (now + timedelta(hours=i)).isoformat(timespec="minutes")
                for i in range(25)
            ],
            apparent_temperature=[50] + [t] * 24,
        ),
    )


@pytest.mark.parametrize(
    "peak,level", [(25.9, "Low"), (26, "Moderate"), (32, "High"), (41, "Extreme")]
)
def test_screen(monkeypatch, peak, level):
    data = dict(
        step=0.045,
        fields=["population", "age65plus", "under15"],
        cells={"0,0": [100, 5, 20], "0,1": [100, None, 20], "0,-1": [None, 5, 20]},
        sites=[[10, 20, "hospital", "Test", "node/1"]],
    )
    monkeypatch.setattr(risk, "read", lambda *_: data)
    cells = risk.screen({"lat": 10, "lon": 20}, [sample(peak)] * 3, now)["cells"]
    assert cells[0]["level"] == level
    assert cells[0]["score"] == round(2 * (peak - 20), 1)
    assert cells[0]["sites"] == [["hospital", "Test", "node/1"]]
    assert all(c["rank"] is None for c in cells[1:])
    assert cells[3]["peak"] is None


def test_require_complete_fresh_forecast():
    row = sample(40)
    assert risk.forecast(row, now + timedelta(hours=2)) == (None, None)
    row["hourly"]["apparent_temperature"][4] = None
    assert risk.forecast(row, now) == (None, None)

def test_all_city_evidence():
    from app.services.india_regions import INDIA_REGIONS

    assert len(INDIA_REGIONS) == 36
    for region in INDIA_REGIONS:
        pop = risk.read(region, ".json")
        assert pop["city"] == region["city"]
        assert pop["asset"] == "WorldPop/GP/100m/pop_age_sex_cons_unadj/IND_2020"
        assert len(pop["cells"]) == 9
        cells = risk.screen(region, [sample(35)] * 9, now)["cells"]
        assert any(c["score"] is not None for c in cells)
        for cell in cells:
            if cell["older"] is None or cell["pop"] is None:
                assert cell["score"] is None
            else:
                assert 0 <= cell["score"] <= 100
        sites = risk.read(region, ".osm.json")
        if sites:
            assert sites["asof"]
            assert sum(len(c["sites"]) for c in cells) <= len(sites["sites"])
