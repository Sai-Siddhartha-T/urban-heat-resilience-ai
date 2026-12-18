"""Batch-cache regional city-centre composites using the existing Landsat QA mask."""
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import argparse, hashlib, json
import ee, httpx
import rasterio
from app.services.india_regions import INDIA_REGIONS, _save_india_product
from app.services.landsat import _cache_dir, _masked_scene, _write_geotiff, COLLECTIONS, _initialize_earth_engine
from app.settings import env


def acquire(region, municipal=None):
    city=region['city']
    x,y=region['lon'],region['lat']
    geometry={'type':'Polygon','coordinates':[[[x-.045,y-.045],[x+.045,y-.045],[x+.045,y+.045],[x-.045,y+.045],[x-.045,y-.045]]]}
    if municipal:
        geometry=municipal["geometry"]
    crs=f'EPSG:{32601+int((x+180)//6)}'
    start='2022-01-01' if city in {'Shillong','Leh','Vijayawada','Sri Vijaya Puram','Kavaratti'} else '2025-01-01'
    params=dict(city=city,aoi=geometry,requested_period=[start,'2026-11-10'],crs=crs,st_qa_max_k=2,collections=COLLECTIONS,version=1)
    if municipal and "outline" in municipal:
        params["outline_source"]=municipal["outline"]
    elif municipal:
        params["municipal_source"]=municipal["source"]
    key=hashlib.sha256(json.dumps(params,sort_keys=True).encode()).hexdigest()
    path=_cache_dir()/f'{key}.tif'
    meta=path.with_suffix('.json')
    if meta.exists() and path.exists():return city,key
    area=ee.Geometry(geometry) if not municipal else ee.Geometry.Rectangle(municipal["bounds"],geodesic=False)
    scenes=(ee.ImageCollection(COLLECTIONS[0]).merge(ee.ImageCollection(COLLECTIONS[1]))
        .filterDate(start,'2026-11-11').filterBounds(area).filter(ee.Filter.eq('PROCESSING_LEVEL','L2SP')))
    ids=scenes.aggregate_array('LANDSAT_PRODUCT_ID').getInfo()
    masked=scenes.map(lambda i:_masked_scene(ee,i,2))
    stack=masked.median().select(['lst','ndvi','ndbi']).addBands(masked.select('lst').count().rename('observation_count')).clip(area)
    stack=stack.addBands(stack.select('lst').mask().unmask(0,False).clip(area).rename('valid_mask'))
    url=stack.float().getDownloadURL(dict(region=area,scale=params.get("outline_source",{}).get("scale",params.get("municipal_source",{}).get("scale",30)),crs=crs,format='GEO_TIFF'))
    response=httpx.get(url,timeout=480,follow_redirects=True)
    if response.is_error:
        raise ValueError(f"Earth Engine {response.status_code} {response.text[:160]}")
    _write_geotiff(response.content,path,geometry)
    with rasterio.open(path) as src:
        count=int(src.read(1,masked=True).count())
        if not count:raise ValueError('Empty composite')
    dates=sorted({f'{i[17:21]}-{i[21:23]}-{i[23:25]}' for i in ids})
    payload=dict(**params,cache={'key':key},processing_level='L2SP',synthetic=False,scene_count=len(ids),
        source='USGS Landsat 8/9 Collection 2 Level-2',scene_ids=ids,acquisition_dates=dates,
        metadata=dict(acquisition_dates=dates,units={'lst':'°C'},method='Median of clear unsaturated observations with ST_QA ≤ 2 K.'))
    tmp=meta.with_suffix('.tmp')
    tmp.write_text(json.dumps(payload),encoding='utf8')
    tmp.replace(meta)
    print(city,count,flush=True)
    return city,key


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('--gcloud',action='store_true')
    args=parser.parse_args()
    if args.gcloud:
        import subprocess,shutil
        from google.oauth2.credentials import Credentials
        token=subprocess.check_output([shutil.which('gcloud'),'auth','print-access-token'],text=True).strip()
        ee.Initialize(Credentials(token),project=env('EARTH_ENGINE_PROJECT'))
    else:_initialize_earth_engine(env('EARTH_ENGINE_PROJECT'))
    from concurrent.futures import as_completed
    failures=[]
    with ThreadPoolExecutor(5) as pool:
        jobs={pool.submit(acquire,r):r['city'] for r in INDIA_REGIONS if not r['deep_city']}
        for job in as_completed(jobs):
            try:_save_india_product(*job.result())
            except Exception as exc:
                failures.append(jobs[job])
                print(jobs[job],type(exc).__name__,str(exc).split('http')[0][:110],flush=True)
    if failures:raise SystemExit(f'Failed: {failures}')
