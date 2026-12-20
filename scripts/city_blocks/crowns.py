import math,json,concurrent.futures,os
from pathlib import Path
import rasterio as rio,numpy as np
from rasterio.warp import transform_bounds
from rasterio.windows import from_bounds
from scipy.ndimage import maximum_filter,label,center_of_mass,gaussian_filter
folder=Path("work/crowns")
folder.mkdir(exist_ok=True)
def collect(item):
 name,d=item
 path=folder/(name+".json")
 if path.exists():return
 lat,lon=d["lat"],d["lon"]
 x=int((lon+180)/360*1024)
 y=int((1-math.asinh(math.tan(math.radians(lat)))/math.pi)*512)
 key=''.join(str(((x>>i)&1)+2*((y>>i)&1)) for i in reversed(range(10)))
 url="https://dataforgood-fb-data.s3.amazonaws.com/forests/v2/global/dinov3_global_chm_v2_ml3/chm/"+key+".tif"
 try:
  with rio.Env(GDAL_DISABLE_READDIR_ON_OPEN="EMPTY_DIR",GDAL_HTTP_TIMEOUT="25",CPL_VSIL_CURL_ALLOWED_EXTENSIONS=".tif"),rio.open(url) as src:
   dx=320/(111320*math.cos(math.radians(lat)))
   dy=320/110540
   bounds=transform_bounds("EPSG:4326",src.crs,lon-dx,lat-dy,lon+dx,lat+dy)
   w=from_bounds(*bounds,transform=src.transform)
   def read(ds,win,n):
    return ds.read(1,window=win,out_shape=(n,640),masked=True).filled(0).astype(float)
   if w.row_off+w.height>src.height:
    split=round(640*(src.height-w.row_off)/w.height)
    key2=''.join(str(((x>>i)&1)+2*(((y+1)>>i)&1)) for i in reversed(range(10)))
    with rio.open(url.replace(key,key2)) as lower:
     assert abs(src.bounds.bottom-lower.bounds.top)<2
     a=np.vstack([read(src,rio.windows.Window(w.col_off,w.row_off,w.width,src.height-w.row_off),split),
                  read(lower,rio.windows.Window(w.col_off,0,w.width,w.row_off+w.height-src.height),640-split)])
   else:
    assert min(w.col_off,w.row_off)>=0 and w.col_off+w.width<=src.width
    a=read(src,w,640)
   a[a>70]=0
   smooth=gaussian_filter(a,1.2)
   peaks,n=label((maximum_filter(smooth,9)==smooth)&(smooth>=3))
   pts=[[round(j-319.5,1),round(i-319.5,1),round(float(a[round(i),round(j)]),1)] for i,j in center_of_mass(smooth,peaks,range(1,n+1)) if a[round(i),round(j)]>=3]
   print(name,key,len(pts),a.max(),flush=True)
   path.write_text(json.dumps(pts))
 except Exception as e:print(name,key,str(e)[:210],flush=True)
items=[]
for f in Path("backend/data/city_blocks").glob("*.json"):
 d=json.loads(f.read_bytes())
 items.append((f.stem,d))
 if "core" in d:items.append((f.stem+"-core",d["core"]))
with concurrent.futures.ThreadPoolExecutor(5) as pool:list(pool.map(collect,items))
