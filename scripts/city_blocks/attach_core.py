from pathlib import Path
import json,base64
for path in Path("work/urban/work/city_blocks").glob("*.json"):
 d=json.loads(path.read_bytes())
 name=path.stem.split("_")[0]
 d["city"]=d["reference"]["city"]=name
 d["rgb"]="data:image/png;base64,"+base64.b64encode(path.with_suffix(".png").read_bytes()).decode()
 dest=Path("backend/data/city_blocks")/(name+".json")
 peak=json.loads(dest.read_bytes())
 assert peak["reference"]["product"]==d["reference"]["product"] and d["streets"] and len(d["buildings"])>len(peak["buildings"])
 peak["core"]=d
 dest.write_text(json.dumps(peak,separators=(",",":")))
 print(name,d["reference"]["name"],len(d["buildings"]))
