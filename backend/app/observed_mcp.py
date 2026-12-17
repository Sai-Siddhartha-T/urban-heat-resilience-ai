"""Start from backend with python -m app.observed_mcp. Local stdio only."""
from mcp.server.fastmcp import FastMCP
from app.schemas.evidence import CityName
from app.services.observed_workflow import run_report

server = FastMCP("Heatwise")


@server.tool()
def observed_report(city: CityName, product: str | None = None) -> dict[str, object]:
    """Build a sourced historical surface heat report for a validated study area."""
    return run_report(city, product)


@server.tool()
def reference_wards(city: CityName, product: str | None = None) -> dict[str, object]:
    """List unapproved reference intersections. No extrapolation beyond observed cells."""
    from app.services.assistant_graph import ward_screen
    return ward_screen.invoke({"city":city,"product":product})


@server.tool()
async def ask_study(city: CityName, product: str, question: str) -> dict[str, object]:
    """Route a question locally to a study specialist for a given product digest."""
    from app.routes.workspace import ObservationQuestion, answer_observation
    return await answer_observation(ObservationQuestion(city=city, product=product, question=question))


if __name__ == "__main__":
    server.run(transport="stdio")
