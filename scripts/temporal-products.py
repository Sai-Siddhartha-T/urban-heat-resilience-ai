"""Run with PYTHONPATH=backend; uses existing ADC and EARTH_ENGINE_PROJECT."""
import argparse
import json
from pathlib import Path
from dotenv import load_dotenv
from app.services.boundaries import boundary_registry
from app.services.temporal import process_temporal, derive_spatial_products

parser = argparse.ArgumentParser()
parser.add_argument("--boundary", default="ahmedabad-core-test")
parser.add_argument("--start", required=True)
parser.add_argument("--end", required=True)
parser.add_argument("--frequency", choices=["monthly", "seasonal"], default="monthly")
parser.add_argument("--output", required=True)
args = parser.parse_args()
load_dotenv()
boundary = next(b for b in boundary_registry() if b["id"] == args.boundary)
if boundary["kind"] != "test_area" and not boundary.get("approved_for_citywide_analysis"):
    raise ValueError("Citywide processing requires a documented approved boundary.")
result = process_temporal(boundary["geometry"], args.start, args.end, args.frequency, cloud_cover_max=100)
result["boundary"] = {k: v for k, v in boundary.items() if k != "geometry"}
output = Path(args.output)
output.parent.mkdir(parents=True, exist_ok=True)
result["spatial_products"] = derive_spatial_products(result["products"], output.with_suffix(".tif"))
output.write_text(json.dumps(result, allow_nan=False), encoding="utf-8")
