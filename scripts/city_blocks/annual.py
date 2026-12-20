import ee, subprocess, shutil, json, sys
from pathlib import Path
from google.oauth2.credentials import Credentials
from app.settings import env

token = subprocess.check_output(
    [shutil.which("gcloud"), "auth", "print-access-token"], text=True
).strip()
ee.Initialize(Credentials(token), project=env("EARTH_ENGINE_PROJECT"))
import concurrent.futures, math, httpx
cover="--cover" in sys.argv
folder=Path("work/cover" if cover else "work/annual")
folder.mkdir(exist_ok=True)
def sample(item):
 name,d=item
 path=folder/(name+".json")
 if path.exists():return
 x,y=d["lon"],d["lat"]
 dx=320/(111320*math.cos(math.radians(y)))
 dy=320/110540
 roi=ee.Geometry.Rectangle([x-dx,y-dy,x+dx,y+dy],geodesic=False)
 trees=ee.ImageCollection("GOOGLE/DYNAMICWORLD/V1").filterBounds(roi).filterDate("2024-01-01","2026-01-01").select("trees").median().multiply(100).round()
 height=ee.ImageCollection("GOOGLE/Research/open-buildings-temporal/v1").filterDate("2020-01-01","2023-01-01").filterBounds(roi).select("building_height").median().multiply(10).round()
 for attempt in range(3):
  try:
   result={}
   for band,n in ([(ee.ImageCollection("ESA/WorldCover/v200").first().select("Map"),64)] if cover else [(ee.ImageCollection("GOOGLE/Research/open-buildings-temporal/v1").filterDate(str(year)+"-01-01",str(year+1)+"-01-01").filterBounds(roi).select("building_height").mosaic().multiply(10).round(),160) for year in (2023,2022,2021,2020,2019,2018,2017,2016)]):
    img=band.unmask(-1).toInt16().reproject(crs="EPSG:4326",crsTransform=[2*dx/n,0,x-dx,0,-2*dy/n,y+dy])
    a=list(img.sampleRectangle(ee.Geometry.Rectangle([x-dx*.999,y-dy*.999,x+dx*.999,y+dy*.999],geodesic=False),defaultValue=-1).getInfo()["properties"].values())[0]
    assert len(a)==len(a[0])==n
    result[str(2023-len(result))]=a
   path.write_text(json.dumps(result))
   print(name,len(a),len(a[0]),flush=True)
   return
  except Exception as e:print(name,str(e)[:180],flush=True)
items=[]
for f in Path("backend/data/city_blocks").glob("*.json"):
 d=json.loads(f.read_bytes())
 items.append((f.stem,d))
 if "core" in d:items.append((f.stem+"-core",d["core"]))
with concurrent.futures.ThreadPoolExecutor(5) as pool:list(pool.map(sample,items))



