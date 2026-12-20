"""Fuse aligned Earth Engine grids without overwriting primary heights."""
import json
from pathlib import Path
import numpy as np
from shapely import Polygon,LineString,STRtree,Point,contains_xy

def enrich(name,d):
 grids=json.loads((Path("work/aligned")/(name+".json")).read_bytes())
 cover=json.loads((Path("work/cover")/(name+".json")).read_bytes())["64"]
 heights=np.array(grids["160"])/10
 obstacles=[]
 for b in d["buildings"]:
  g=Polygon(b["pts"]).buffer(0)
  obstacles.append(g)
  if b["h"] is not None:continue
  a,c,r,t=g.bounds
  i,j=np.mgrid[max(0,int((c+320)/4)):min(160,int((t+320)/4)+1),max(0,int((a+320)/4)):min(160,int((r+320)/4)+1)]
  vals=heights[i,j][contains_xy(g,j*4-318,i*4-318)]
  if vals.size and 2<=np.median(vals)<=100:b["prior"]=round(float(np.median(vals)),1)
 obstacles.extend(Polygon(p).buffer(0) for p in d["water"] if len(p)>=3)
 index=STRtree(obstacles)
 routes=[]
 candidates=[]
 lamps=[]
 for line,k in d["streets"]:
  if len(line)<2:continue
  road=LineString(line)
  width=10 if k in ["motorway","trunk","primary","secondary"] else 1.8 if k=="path" else 3.6 if k=="service" else 5.5
  routes.append(road.buffer(width/2))
  for sign in [-1,1]:
   side=road.offset_curve(sign*(width/2+2))
   for i in range(4,int(side.length),10):
    pt=side.interpolate(i)
    if max(abs(pt.x),abs(pt.y))>316:continue
    if index.query(pt,predicate="dwithin",distance=1.2).size:continue
    (lamps if width>=5 and i%40==4 else candidates).append(pt)
 mask=STRtree(routes)
 canopy=[]
 for i,row in enumerate(grids["64"]):
  for j,v in enumerate(row):
   if v<50 and cover[i][j]!=10:continue
   pt=Point(j*10-315,i*10-315)
   if not index.query(pt,predicate="dwithin",distance=1).size and not mask.query(pt,predicate="intersects").size:canopy.append(pt)
 def xy(p):return [round(p.x,1),round(p.y,1)]
 d["canopy"]=list(map(xy,canopy))
 trees=STRtree(canopy)
 d["planting"]=[xy(p) for p in candidates if not mask.query(p,predicate="intersects").size and not trees.query(p,predicate="dwithin",distance=4).size]
 d["lamps"]=[xy(p) for p in lamps if not mask.query(p,predicate="intersects").size]
 print(name,len(canopy),len(d["planting"]),len(d["lamps"]),sum("prior" in b for b in d["buildings"]))
for f in Path("backend/data/city_blocks").glob("*.json"):
 d=json.loads(f.read_bytes())
 enrich(f.stem,d)
 if "core" in d:enrich(f.stem+"-core",d["core"])
 f.write_text(json.dumps(d,separators=(",",":")))
