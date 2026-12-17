"""Core study area overlays. Keep modelled residents on the native WorldPop grid."""
from pathlib import Path
from functools import lru_cache
import numpy as np
import rasterio
from rasterio.warp import reproject, Resampling
from shapely.geometry import shape
from app.services.boundaries import boundary_registry
from app.services.landsat import _cache_dir

ROOT = Path(__file__).resolve().parents[2] / "data/context"


def seasonal(path):
    from sklearn.ensemble import RandomForestRegressor
    import shap
    with rasterio.open(path) as src:
        cube = src.read().reshape(6, 3, -1).transpose(0, 2, 1)
        west = np.indices(src.shape)[1].ravel() < src.width * .7
    cube[cube == -9999] = np.nan
    cube[(cube[:,:,0] == 0) & (cube[:,:,1] == 0) & (cube[:,:,2] == 0)] = np.nan
    def pairs(years, mask):
        x = cube[years][:, mask].reshape(-1, 3)
        y = cube[np.array(years)+1][:, mask, 0].ravel()
        valid = np.all(np.isfinite(x), axis=1) & np.isfinite(y) & (np.abs(x[:,1:]) <= 1).all(axis=1)
        return x[valid], y[valid]
    train, target = pairs([0,1,2,3], west)
    test, actual = pairs([4], ~west)
    if len(train)<500 or len(test)<100:
        return None
    model = RandomForestRegressor(n_estimators=40, max_depth=7, min_samples_leaf=25, random_state=42)
    model.fit(train, target)
    errors = np.abs(model.predict(test)-actual)
    baseline = np.abs(test[:,0]-actual).mean()
    values = shap.TreeExplainer(model).shap_values(test[::5])
    latest = cube[-1]
    latest = latest[np.isfinite(latest).all(axis=1) & (np.abs(latest[:,1:])<=1).all(axis=1)]
    return dict(window="January–May" if "extended" in path.name else "March–May", train=len(train), test=len(test), mae=float(errors.mean()), baseline=float(baseline),
                p90=float(np.percentile(errors,90)), forecast=float(model.predict(latest).mean()) if errors.mean()<baseline and len(latest) else None,
                shap=dict(zip(["Prior LST","NDVI","NDBI"], np.abs(values).mean(axis=0).tolist())))


def overlay(src, values, dst, method):
    out = np.full(dst.shape, np.nan, dtype="float32")
    reproject(values, out, src_transform=src.transform, src_crs=src.crs, src_nodata=-9999,
              dst_transform=dst.transform, dst_crs=dst.crs, dst_nodata=np.nan, resampling=method)
    return out


@lru_cache(maxsize=12)
def calculate(city, key, threshold, signature):
    with rasterio.open(ROOT/f"{city}-population.tif") as pop, rasterio.open(ROOT/f"{city}-cover.tif") as cover, rasterio.open(_cache_dir()/f"{key}.tif") as thermal:
        total, older = pop.read()
        lst = thermal.read(thermal.descriptions.index("lst")+1, masked=True).filled(-9999)
        heat = overlay(thermal, lst, pop, Resampling.average)
        land = cover.read(1)
        built = overlay(cover, np.where(land>0,(land==50).astype(float),-9999), pop, Resampling.average)
        valid = (total>=0) & (older>=0) & np.isfinite(heat)
        hot = valid & (heat>=threshold)
        if not valid.any():
            return None
        sites=[]
        for row in range(0,pop.height,12):
            for col in range(0,pop.width,12):
                window=np.s_[row:row+12,col:col+12]
                mask=hot[window] & (built[window]>=.5)
                if not mask.any(): continue
                persons=total[window][mask].sum()
                if persons<=0: continue
                y,x=np.where(mask)
                lon,lat=pop.xy(row+int(y.mean()),col+int(x.mean()))
                sites.append(dict(id=f"{row//12+1}-{col//12+1}",lat=round(lat,5),lon=round(lon,5),
                                  residents=round(float(persons)), older=round(float(older[window][mask].sum())),
                                  mean=float(np.average(heat[window][mask],weights=total[window][mask]))))
        return dict(residents=round(float(total[valid].sum())), exposed=round(float(total[hot].sum())),
                    older=round(float(older[hot].sum())), sites=sorted(sites,key=lambda s:-s["older"]),
                    model=seasonal(ROOT/(f"{city}-extended.tif" if city=="Hyderabad" else f"{city}-summer.tif")))


def context(city, key, payload, threshold):
    if not any(b["city"]==city and b["id"]==city.lower()+"-core-test" and
               shape(b["geometry"]).equals(shape(payload["aoi"])) for b in boundary_registry()):
        return None
    paths=[ROOT/f"{city}-{kind}.tif" for kind in ("population","cover","extended" if city=="Hyderabad" else "summer")]+[_cache_dir()/f"{key}.tif"]
    if not all(p.is_file() for p in paths):
        return None
    return calculate(city,key,threshold,tuple(p.stat().st_mtime_ns for p in paths))
