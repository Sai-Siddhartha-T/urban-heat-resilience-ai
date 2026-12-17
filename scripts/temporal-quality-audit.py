"""Audit existing real products without replacing or regenerating observations."""
import json
from pathlib import Path
import numpy as np
import rasterio
from app.services.landsat import _cache_dir

rows=[]
for filename in ['temporal-months.json','temporal-seasons.json','temporal-winter.json','temporal-january.json']:
    report=json.loads((Path('docs/evidence')/filename).read_text())
    for item in report['products']:
        row={'period':item['label'],'status':item['status']}
        if item['status']=='missing':
            row.update(reason=item['reason'], coverage_pct=0)
        else:
            p=item['product']; start,end=p['requested_period']
            row.update(requested_period=[start,end],coverage_pct=p['valid_pixel_coverage_pct'],
                acquisition_dates=[s['acquisition_date'] for s in p['scenes']],
                dates_in_range=all(start<=s['acquisition_date'][:10]<=end for s in p['scenes']),
                qa=p['provenance'],method=p['compositing_method'],native_thermal_resolution_m=100)
            with rasterio.open(_cache_dir()/(p['cache']['key']+'.tif')) as src:
                count=src.read(src.descriptions.index('observation_count')+1,masked=True)
                valid=count.compressed()
                row.update(crs=str(src.crs),transform=list(src.transform),shape=[src.height,src.width],
                    counts_integer_and_nonnegative=bool(np.all((valid>=0)&(valid==np.floor(valid)))),
                    counts_bounded_by_selected_scenes=bool(np.all(valid<=p['scene_count'])),
                    count_band_present=True,
                    counts={str(v):int((valid==v).sum()) for v in np.unique(valid)},
                    count_nodata_pixels=int(np.ma.getmaskarray(count).sum()),
                    count_encoding='earlier seasonal cache masks zero-count pixels' if filename=='temporal-seasons.json' else 'zero within AOI; NoData outside',
                    caveat='Counts measure scene samples, not independent dates; two-observation minimum for persistence.')
        rows.append(row)
available=[r for r in rows if r['status']=='available']
for r in available:
    r['aligned_with_other_products']=all((r['crs'],r['transform'],r['shape']) == (s['crs'],s['transform'],s['shape']) for s in available)
Path('docs/evidence/temporal-quality-audit.json').write_text(
    json.dumps(rows, indent=2), encoding='utf-8'
)
bars=[]
for i,r in enumerate(rows):
    y=80+i*42
    bars.append(f'<text x="20" y="{y+16}">{r["period"]}</text><rect x="200" y="{y}" width="{r["coverage_pct"]*4}" height="24" fill="#217c80"/><text x="620" y="{y+16}">{r["coverage_pct"]:.2f}% — {r["status"]}</text>')
svg='<svg xmlns="http://www.w3.org/2000/svg" width="950" height="600" viewBox="0 0 950 600"><rect width="950" height="600" fill="#fafaf6"/><g font-family="sans-serif" font-size="14" fill="#173332"><text x="20" y="30" font-size="22">Historical core-area Landsat valid-data coverage</text><text x="20" y="55">QA-masked observations; no citywide inference or live temperatures</text>'+''.join(bars)+'<text x="20" y="530">Missing: no valid composite pixels after cloud/shadow, saturation and ST uncertainty masks.</text><text x="20" y="555">The saved evidence does not isolate how much each mask contributed; no values were substituted.</text><text x="20" y="580">High spatial coverage does not ensure repeated temporal sampling: May has at most one sample/pixel.</text></g></svg>'
Path('docs/evidence/temporal-coverage.svg').write_text(svg, encoding='utf-8')
