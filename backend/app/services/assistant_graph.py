"""Read-only topic routing and evidence-bound specialist tools."""
from typing import TypedDict
import httpx
from langchain_core.tools import tool
from langgraph.graph import StateGraph, START, END
from app.services.llm.nugen import nugen_provider
from app.services.observed_workflow import Selection


@tool(args_schema=Selection)
def ward_screen(city: str, product: str | None = None):
    """Identify reference wards intersecting actual thermal observations."""
    from app.services.ward_reference import intersect
    result = intersect(city, product)
    result.pop("outline")
    for row in result["rows"]:
        row.pop("geometry")
    return result


@tool
def evidence_answer(topic: str, facts: dict[str,str]) -> str:
    """Return a precomputed, source-bound answer without generating numerical claims."""
    return facts.get(topic, facts["unknown"])


class Request(TypedDict, total=False):
    city: str
    product: str
    question: str
    provider: str
    topics: dict[str,str]
    labels: dict[str,list[str]]
    topic: str
    used: str
    answer: str
    agent: str


async def route(state):
    labels = {"wards":["ward","district","municipal"], **state["labels"]}
    q = state["question"].lower()
    topic = next((key for key, words in labels.items() if any(w in q for w in words)), "unknown")
    if state["provider"] == "nugen" and topic == "unknown":
        try:
            reply = await nugen_provider.complete([
                {"role":"system","content":"Select one analysis tool. Respond with only one label: "+", ".join([*labels,"unknown"])},
                {"role":"user","content":state["question"]}])
            choice = str(reply.get("content") or "").strip().lower()
            if choice in labels:
                return {"topic":choice,"used":"nugen"}
        except (httpx.HTTPError,ValueError,RuntimeError):
            pass
    return {"topic":topic,"used":"local"}


async def geography(state):
    result = await ward_screen.ainvoke({"city":state["city"],"product":state["product"]})
    names = ", ".join(r["name"] for r in result["rows"][:6])
    return {"agent":"Spatial analysis","answer":f"{len(result['rows'])} reference features overlap valid pixels. {names}. {result['scope']}"}


def specialist(state):
    topic = state["topic"]
    agent = {"risk":"Population exposure","prediction":"Seasonal modelling","drivers":"Environmental analysis",
             "optimizer":"Feasibility review","simulator":"Scenario review"}.get(topic,"Thermal analysis")
    return {"agent":agent,"answer":evidence_answer.invoke({"topic":topic,"facts":state["topics"]})}


graph = StateGraph(Request)
graph.add_node("route",route)
graph.add_node("geography",geography)
graph.add_node("specialist",specialist)
graph.add_edge(START,"route")
graph.add_conditional_edges("route",lambda s:"geography" if s["topic"]=="wards" else "specialist",["geography","specialist"])
graph.add_edge("geography",END)
graph.add_edge("specialist",END)
assistant = graph.compile()
