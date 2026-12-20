"""Run from work/urban after candidates, buildings and roads."""
import json,math,shutil
from pathlib import Path
from shapely.geometry import shape
root=Path("work")
out={}
for t in json.loads((root/"block-centres.json").read_text()):
 name=t["city"]
 city=name.split("_")[0]
 rows=json.loads((root/"footprints"/(name+".json")).read_bytes())
 roads=json.loads((root/"blocks"/(name+".json")).read_bytes())["streets"]
 if not roads:continue
 n=0
 for row in rows:
  p=shape(row["geometry"]).centroid
  if abs(p.x-t["lon"])*111320*math.cos(math.radians(t["lat"]))<320 and abs(p.y-t["lat"])*110540<320:n+=1
 score=min(n,300)*min(1,len(roads)/10)
 if city not in out or score>out[city][0]:out[city]=(score,t)
assert len(out)==8
rows=[v for _,v in out.values()]
for v in rows:print(v["city"],out[v["city"].split("_")[0]][0])
(root/"targets.json").write_text(json.dumps(rows))
shutil.copyfile("../wells.parquet",root/"wells.parquet")
