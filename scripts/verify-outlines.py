from pathlib import Path
import json,runpy
from app.services.observations import catalog
from app.services.boundaries import ROOT
check=runpy.run_path(str(Path(__file__).with_name("verify-overlays.py")))["check"]
rows=[]
failed=[]
for city,record in json.loads((ROOT/"outline-sources.json").read_text()).items():
    try:
        products=catalog(city)
        key=next(k for k,(p,_,_) in products.items() if p.get("outline_source")==record)
        assert key!=next(iter(products))
        row=check(city,key)
        rows.append(dict(**row,grid_m=record["scale"],outline=record["sha256"]))
        print(city,row["coverage_pct"],row["matched"],flush=True)
    except Exception as e:
        print(city,type(e).__name__,str(e)[:120],flush=True)
        failed.append(city)
if failed: raise SystemExit(f"Failed: {failed}")
Path('docs/evidence/outline-overlays.json').write_text(json.dumps(rows,indent=2))
