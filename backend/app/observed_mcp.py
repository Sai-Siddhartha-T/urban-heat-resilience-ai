"""Start from backend with python -m app.observed_mcp. Local stdio only."""
from mcp.server.fastmcp import FastMCP
from app.schemas.evidence import CityName
from app.services.observed_workflow import run_report

server = FastMCP("Heatwise")


@server.tool()
def observed_report(city: CityName, product: str | None = None) -> dict:
    """Build a sourced historical surface heat report for a validated study area."""
    return run_report(city, product)


if __name__ == "__main__":
    server.run(transport="stdio")
