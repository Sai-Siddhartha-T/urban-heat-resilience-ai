"""Verify all regional overlays offline against native observations and mask."""
from pathlib import Path
import json
import rasterio
from rasterio.warp import transform
from rasterio.transform import from_bounds
from app.services.india_regions import INDIA_REGIONS,cached_map,render_landsat_geotiff_png,inspect_india_city_pixel
from app.services.landsat import _cache_dir
import numpy as np

def check(city,product=None):
    d=cached_map(city,product)['landsat']
    key=d['product_id']
    layout=d['lst_overlay']
    west,south,east,north=layout['bounds']
    stops,colors=zip(*layout['stops'])
    png=render_landsat_geotiff_png(city,'lst',key)
    from PIL import Image
    from io import BytesIO
    rgba=np.asarray(Image.open(BytesIO(png))).transpose(2,0,1)
    _,height,width=rgba.shape
    assert (height,width)==(layout['height'],layout['width'])
    xs,ys=transform('EPSG:4326','EPSG:3857',[west,east],[south,north])
    grid=from_bounds(xs[0],ys[0],xs[1],ys[1],width,height)
    with rasterio.open(_cache_dir()/f'{key}.tif') as src:
        valid=np.argwhere(rgba[3]==255)
        assert len(valid)>0 and set(np.unique(rgba[3]))<={0,255}
        selected=valid[::max(1,len(valid)//100)]
        x,y=grid*(selected[:,1]+.5,selected[:,0]+.5)
        sx,sy=transform('EPSG:3857',src.crs,x,y)
        band=src.read(src.descriptions.index('lst')+1,masked=True)
        checked=0
        for (r,c),a,b in zip(selected,sx,sy):
            i,j=src.index(a,b)
            v=band[i,j]
            if np.ma.is_masked(v):continue
            expected=[round(np.interp(v,stops,channel)) for channel in zip(*(bytes.fromhex(code[1:]) for code in colors))]
            if np.max(abs(rgba[:3,r,c].astype(int)-expected))<=1:checked+=1
        assert checked==len(selected),(city,checked,len(selected))
        lon,lat=transform('EPSG:3857','EPSG:4326',x[:1],y[:1])
        cell=inspect_india_city_pixel(city,lat[0],lon[0],key)['landsat_pixel']
        assert cell and cell['values']['lst'] is not None,city
    return dict(city=city,product=key,source=layout['source_crs'],bounds=layout['bounds'],period=d['period'],coverage_pct=round(d['coverage_pct'],2),valid_png_pixels=len(valid),transparent_png_pixels=int((rgba[3]==0).sum()),matched=checked,sampled=len(selected))
if __name__=='__main__':
    rows=[]
    for region in INDIA_REGIONS:
        item=check(region['city'])
        rows.append(item)
        print(item['city'],item['matched'],item['sampled'],item['coverage_pct'],flush=True)
    Path('docs/evidence/landsat-overlays.json').write_text(json.dumps(rows,indent=2))
