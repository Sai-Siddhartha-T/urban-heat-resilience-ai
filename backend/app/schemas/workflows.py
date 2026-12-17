"""Typed contracts shared by API, LangChain, LangGraph and MCP."""
from typing import Any, Literal
from pydantic import BaseModel, ConfigDict, Field, model_validator
from app.schemas.evidence import CityName


class Contract(BaseModel):
    model_config = ConfigDict(extra='forbid', allow_inf_nan=False)


class ToolInput(Contract):
    city: CityName = 'Ahmedabad'
    product: str | None = Field(None, pattern=r'^[a-f0-9]{64}$')
    compare_product: str | None = Field(None, pattern=r'^[a-f0-9]{64}$')
    region_id: int | None = Field(None, ge=1)
    input_asset_id: str | None = Field(None, max_length=100)
    scenario: dict[str, Any] | None = None


class ToolOutput(Contract):
    status: Literal['available','partial','unavailable','failed']
    kind: Literal['observed','modelled','predicted','hypothetical','mixed'] = 'observed'
    city: CityName
    data: dict[str, Any] = Field(default_factory=dict)
    provenance: list[dict[str, Any]] = Field(default_factory=list)
    missing_inputs: list[str] = Field(default_factory=list)
    limitations: list[str] = Field(default_factory=list)


class HeatAnalysisResponse(ToolOutput):
    pass


class HotspotExplanation(ToolOutput):
    pass


class EnvironmentalDriverAnalysis(ToolOutput):
    pass


class HeatRiskAssessment(ToolOutput):
    pass


class MitigationScenario(ToolOutput):
    pass


class OptimizationResult(ToolOutput):
    pass


class CityHeatReport(ToolOutput):
    pass


WorkflowKind = Literal['heat','environmental','prediction','risk','mitigation','optimization','strategy','assistant']


class WorkflowRequest(ToolInput):
    workflow: WorkflowKind = 'heat'
    question: str = Field('', max_length=2000)
    provider: Literal['auto','nugen','groq','gemini','local'] = 'auto'


class ApprovalDecision(Contract):
    decision: Literal['approve','reject','modify']
    comment: str = Field('', max_length=2000)
    expected_revision: int = Field(ge=0)
    changes: WorkflowRequest | None = None

    @model_validator(mode='after')
    def require_changes(self):
        if self.decision == 'modify' and self.changes is None:
            raise ValueError('Modification requires revised workflow inputs.')
        return self


class GroundedFinding(Contract):
    evidence_id: str
    statement: str = Field(max_length=700)


class GroundedExplanation(Contract):
    summary: str = Field(max_length=2000)
    findings: list[GroundedFinding] = Field(default_factory=list,max_length=8)
    limitations: list[str] = Field(default_factory=list,max_length=10)


class ToolPlan(Contract):
    tools: list[str] = Field(min_length=1,max_length=6)
    rationale: str = Field(max_length=1000)
