from typing import Literal

from pydantic import BaseModel, Field


class AnalysisRequest(BaseModel):
    network: Literal["ethereum", "polygon", "arbitrum", "optimism"] = "ethereum"
    address: str = Field(pattern=r"^0x[0-9a-fA-F]{40}$")


class Finding(BaseModel):
    id: str
    title: str
    severity: Literal["info", "low", "medium", "high"]
    evidence: str
    remediation: str
    confidence: Literal["signal", "observed"] = "signal"


class Report(BaseModel):
    network: str
    address: str
    mode: str
    provider: str
    block: str
    findings: list[Finding]
    risk_score: int
    retrieved_context: list[dict]
    agent_trace: list[dict]
    advisory: str
    limitations: list[str]
