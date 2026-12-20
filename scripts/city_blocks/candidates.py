"""Find the highest-ranked built-up alternative for sparse urban scenes."""
from pathlib import Path
import httpx,json,concurrent.futures,sys
def get(f):
 d=json.loads(f.read_bytes())
 if d["island"] or len(d["buildings"])>=100:return []
 r=httpx.get(sys.argv[1]+"/api/india/explain",params={"city":f.stem},timeout=100).json()
 return [dict(a,city=f.stem+"_"+a["name"].split()[-1],product=r["product"]) for a in r["areas"] if a["name"].startswith("Hotspot ") and a["name"]!="Hotspot 1"][:6]
with concurrent.futures.ThreadPoolExecutor(2) as p:
 rows=sum(p.map(get,Path("backend/data/city_blocks").glob("*.json")),[])
Path("work/urban/work").mkdir(parents=True,exist_ok=True)
Path("work/urban/work/block-centres.json").write_text(json.dumps(rows))
print(len(rows))
