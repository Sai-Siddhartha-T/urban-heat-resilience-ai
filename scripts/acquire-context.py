"""Acquire native population counts, land cover and matched seasonal training data."""
import json
from pathlib import Path
import ee, httpx, rasterio
from app.services.landsat import _masked_scene, COLLECTIONS, _initialize_earth_engine
from app.settings import env
from app.services.boundaries import boundary_registry

def acquire():
    _initialize_earth_engine(env("EARTH_ENGINE_PROJECT"))
    root=Path(__file__).resolve().parents[1]/"backend/data/context"
    root.mkdir(exist_ok=True)
    for kind in ("population","cover","summer"):
        for b in boundary_registry():
            if b["kind"]!="test_area" or not b["id"].endswith("-core-test"): continue
            city=b["city"]
            extended=city=="Hyderabad" and kind=="summer"
            path=root/f"{city}-extended.tif" if extended else root/f"{city}-{kind}.tif"
            if path.exists():continue
            try:
                region=ee.Geometry(b["geometry"])
                params=dict(region=region,format="GEO_TIFF")
                if kind=="population":
                    pop=ee.Image("WorldPop/GP/100m/pop_age_sex_cons_unadj/IND_2020")
                    old=pop.select([f"{s}_{n}" for s in "MF" for n in (65,70,75,80)]).reduce(ee.Reducer.sum()).rename("older")
                    image=pop.select("population").addBands(old)
                    proj=pop.select("population").projection().getInfo()
                    params.update(crs=proj["crs"],crs_transform=proj["transform"])
                elif kind=="cover":
                    image=ee.Image("ESA/WorldCover/v200/2021").select("Map")
                    params.update(crs="EPSG:32643",scale=10)
                else:
                    stack=[]
                    for year in range(2021,2027):
                        coll=ee.ImageCollection(COLLECTIONS[0]).merge(ee.ImageCollection(COLLECTIONS[1])).filterBounds(region).filterDate(f"{year}-01-01" if extended else f"{year}-03-01",f"{year}-06-01").filter(ee.Filter.eq("PROCESSING_LEVEL","L2SP")).map(lambda i:_masked_scene(ee,i,3 if extended else 2))
                        stack.append(coll.median().select(["lst","ndvi","ndbi"]).updateMask(coll.select("lst").count().gte(2)))
                    image=ee.Image.cat(stack)
                    params.update(crs="EPSG:32643",scale=90)
                url=image.clip(region).toFloat().unmask(-9999).getDownloadURL(params)
                response=httpx.get(url,timeout=180,follow_redirects=True)
                response.raise_for_status()
                tmp=path.with_suffix(".part")
                tmp.write_bytes(response.content)
                with rasterio.open(tmp) as src:
                    print(city,kind,src.shape,src.count,src.descriptions[:3],flush=True)
                    assert (src.read(1)>-9999).any()
                tmp.replace(path)
            except Exception as e:
                print(city,kind,type(e).__name__,getattr(getattr(e,"response",None),"status_code",None),flush=True)
if __name__=="__main__":acquire()
