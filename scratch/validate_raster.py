import rasterio, json, os, sys
path = r'd:\Urban-Heat-Resilience-AI\backend\data\landsat\5691e6382d1dfd87ac2c9acaff9f8c3b670401e728eff8ea8397de117368ce34.tif'
with rasterio.open(path) as src:
    print('Count:', src.count)
    print('CRS:', src.crs)
    print('Transform:', src.transform)
    print('Width, Height:', src.width, src.height)
    print('dtype:', src.dtypes)
    print('nodata:', src.nodata)
    band1 = src.read(1)
    print('Band1 min/max:', band1.min(), band1.max())
    mask = src.read_masks(1)
    print('Valid pixel count (mask>0):', (mask>0).sum())

