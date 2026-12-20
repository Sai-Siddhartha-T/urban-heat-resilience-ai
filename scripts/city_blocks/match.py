import json,math,re
from pathlib import Path
from shapely import Polygon,Point,STRtree,contains_xy,LineString
import numpy as np

def match(name,d):
 grids=json.loads(Path("work/annual",name+".json").read_bytes())
 rasters=np.array(list(grids.values()))/10
 dx=111320*math.cos(math.radians(d["lat"]))
 def local(node):return [round((node["lon"]-d["lon"])*dx,2),round((d["lat"]-node["lat"])*110540,2)]
 nodes=[]
 ways=[]
 for row in json.loads(Path("work/osmMap",name+".json").read_bytes()):
  if row["type"]=="node":
   xy=local(row)
   if max(map(abs,xy))<320:nodes.append([*xy,row["id"]])
  else:
   h=re.fullmatch(r"(\d+(?:\.\d+)?)\s*m?",row["tags"]["height"])
   if h and 2<=float(h[1])<=300:ways.append((Polygon(list(map(local,row["geometry"]))).buffer(0),float(h[1]),row["id"]))
 polygons=[]
 for b in d["buildings"]:
  g=Polygon(b["pts"]).buffer(0)
  polygons.append(g)
  if b["h"] or b.get("prior"):continue
  b.pop("sourceHeight",None)
  for poly,h,ref in ways:
   if g.intersection(poly).area/g.union(poly).area>=.7:
    b["sourceHeight"]=[h,"OSM",ref]
    break
  if "sourceHeight" in b:continue
  a,c,r,t=g.bounds
  i,j=np.mgrid[max(0,int((c+320)/4)):min(160,int((t+320)/4)+1),max(0,int((a+320)/4)):min(160,int((r+320)/4)+1)]
  inside=contains_xy(g,j*4-318,i*4-318)
  if not inside.any():continue
  values=rasters[:,i[inside],j[inside]]
  for year,vals in zip(grids,values):
   good=vals[(vals>=2)&(vals<=100)]
   if good.size and good.size*2>=vals.size:
    b["sourceHeight"]=[round(float(np.median(good)),1),"model",int(year)]
    break
 if not Path('work/crowns',name+'.json').exists():raise ValueError(name)
 index=STRtree(polygons+[LineString(s).buffer(1) for s,k in d["streets"] if len(s)>1])
 pts=json.loads(Path("work/crowns",name+".json").read_bytes())
 d["treeNodes"]=nodes
 d["crowns"]=[p for p in pts if not index.query(Point(*p[:2]),predicate="intersects").size and all(math.dist(p[:2],n[:2])>4 for n in nodes)]
 print(name,len(nodes),len(d["crowns"]),sum("sourceHeight" in b for b in d["buildings"]))
for f in Path("backend/data/city_blocks").glob("*.json"):
 d=json.loads(f.read_bytes())
 try:
  match(f.stem,d)
  if "core" in d:match(f.stem+"-core",d["core"])
 except (FileNotFoundError,ValueError) as e:print("missing",e);continue
 f.write_text(json.dumps(d,separators=(",",":")))
