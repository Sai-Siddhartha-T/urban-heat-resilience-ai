"""Read-only, shared observation tools for HTTP and local MCP clients."""
from typing import TypedDict

from langchain_core.tools import tool
from langgraph.graph import END, START, StateGraph
from pydantic import BaseModel, Field

from app.schemas.evidence import CityName
from app.schemas.workflows import HeatAnalysisResponse
from app.services.observations import analyze


class Selection(BaseModel):
    city: CityName
    product: str | None = Field(None, pattern=r"^[a-f0-9]{64}$")


@tool(args_schema=Selection)
def observed_heat(city: CityName, product: str | None = None) -> dict:
    """Summarise verified historical Landsat temperatures, hotspots and environmental associations."""
    d = analyze(city, product)
    fields = ("period", "scope", "scene_count", "coverage_pct", "statistics", "drivers",
              "hotspot_threshold_c", "hotspot_area_km2", "methodology", "blockers")
    summary = {k: d[k] for k in fields}
    if d.get("study"):
        summary["study"] = d["study"]
    summary["hotspot_count"] = len(d["hotspots"]["features"])
    summary["persistence"] = {k:v for k,v in d["persistence"].items() if k != "layer"}
    return HeatAnalysisResponse(
        city=city, status="available", data=summary, limitations=d["limitations"],
        provenance=[{"product": d["product_id"], "asset": d["asset_id"], "source": d["provenance"]}]
    ).model_dump(mode="json")


class State(TypedDict, total=False):
    selection: dict
    evidence: dict
    report: str


def collect(state: State):
    return {"evidence": observed_heat.invoke(state["selection"])}


def report(state: State):
    result = state["evidence"]
    d = result["data"]
    stats = d["statistics"]
    source = result["provenance"][0]
    lines = [
        f"# Heatwise | {result['city']} | Historical surface heat",
        d["scope"], " to ".join(d["period"]),
        f"Valid pixels: {stats['count']:,} ({d['coverage_pct']:.2f}% coverage)",
        f"Surface temperature (°C): mean {stats['mean']:.2f}, median {stats['median']:.2f}, range {stats['min']:.2f}–{stats['max']:.2f}",
        f"Hotspots: {d['hotspot_count']} regions covering {d['hotspot_area_km2']:.2f} km² at or above {d['hotspot_threshold_c']:.2f} °C.",
        "## Environmental associations",
    ]
    for row in d["drivers"]:
        value = row["pearson_r"]
        correlation = "unavailable" if value is None else f"{value:.3f}"
        lines.append(f"- {row['indicator']} Pearson r = {correlation} ({row['paired_pixels']} pairs)")
    if study := d.get("study"):
        lines.extend(["## Modelled exposure", f"WorldPop 2020 India age/sex estimates in cells with mean surface temperature at or above the study threshold: {study['exposed']:,} residents, including {study['older']:,} aged 65+. Historical population overlap only. No individual risk inferred."])
        if model := study["model"]:
            lines.extend(["## Experimental seasonal model", f"{model['window']} Landsat medians, 2021–2026. Eastern 30% held out in 2026. MAE {model['mae']:.2f} °C versus persistence {model['baseline']:.2f} °C. One validation season only."])
            if model["forecast"] is not None:
                lines.append(f"Experimental 2027 seasonal mean surface temperature: {model['forecast']:.2f} °C.")
    lines.extend(["## Methodology", *filter(None, d["methodology"].values()),
                  "## Limitations", *result["limitations"], "## Source",
                  f"Landsat product {source['product']}", f"Registered asset {source['asset']}"])
    return {"report": "\n\n".join(lines)}


builder = StateGraph(State)
builder.add_node("collect", collect)
builder.add_node("summarize", report)
builder.add_edge(START, "collect")
builder.add_edge("collect", "summarize")
builder.add_edge("summarize", END)
workflow = builder.compile()


def run_report(city: CityName, product: str | None = None):
    selection = Selection(city=city, product=product)
    return workflow.invoke({"selection": selection.model_dump()})
