"""Run the native solver outside the HTTP server. Exchange JSON only."""
import json
import subprocess
import sys
from pathlib import Path


def isolated(zones, **options):
    from fastapi import HTTPException
    try:
        result = subprocess.run(
            [sys.executable, "-m", "app.services.solver_worker"],
            cwd=Path(__file__).resolve().parents[2],
            input=json.dumps([zones, options], allow_nan=False), text=True,
            capture_output=True, timeout=60, check=True)
        return json.loads(result.stdout.splitlines()[-1])
    except subprocess.TimeoutExpired:
        raise HTTPException(504, "Optimization timed out. Reduce the selected area.") from None
    except (subprocess.CalledProcessError, ValueError, IndexError, OSError):
        raise HTTPException(503, "Solver worker failed. No recommendation was saved.") from None


if __name__ == "__main__":
    from app.services.optimization import optimize
    zones, options = json.load(sys.stdin)
    print(json.dumps(optimize(zones, **options), allow_nan=False))
