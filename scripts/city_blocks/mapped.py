import json,math,httpx,time
from pathlib import Path
folder=Path("work/osmMap")
folder.mkdir(exist_ok=True)
def collect(name,d):
 path=folder/(name+".json")
 if path.exists():return
 y,x=d["lat"],d["lon"]
 dx=330/(111320*math.cos(math.radians(y)))
 dy=330/110540
 url=f"https://api.openstreetmap.org/api/0.6/map.json?bbox={x-dx:.7f},{y-dy:.7f},{x+dx:.7f},{y+dy:.7f}"
 try:
  r=httpx.get(url,timeout=60,headers={"User-Agent":"Heatwise/1.0 (urban heat research)"})
  r.raise_for_status()
  obj=r.json()
  nodes={n["id"]:n for n in obj["elements"] if n["type"]=="node"}
  rows=[]
  for n in obj["elements"]:
   tags=n.get("tags",{})
   if n["type"]=="node" and tags.get("natural")=="tree":rows.append(n)
   if n["type"]=="way" and "building" in tags and "height" in tags:
    n["geometry"]=[nodes[i] for i in n["nodes"]]
    rows.append(n)
  path.write_text(json.dumps(rows))
  print(name,len(rows),flush=True)
 except Exception as e:print(name,str(e)[:100],flush=True)
 time.sleep(2)
for f in Path("backend/data/city_blocks").glob("*.json"):
 d=json.loads(f.read_bytes())
 collect(f.stem,d)
 if "core" in d:collect(f.stem+"-core",d["core"])
