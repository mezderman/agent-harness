# Music domain output schemas.

from pydantic import BaseModel, Field


class MixIssue(BaseModel):
    track_name: str
    issue: str
    severity: str | None = None
    evidence: str | None = None


class MixAnalysisOutput(BaseModel):
    status: str = "ok"
    reason: str | None = None
    output: list[MixIssue] = Field(default_factory=list)


class ChainStep(BaseModel):
    track_name: str
    plugin: str
    action: str
    starter_setting: str | None = None


class ChainDesignOutput(BaseModel):
    status: str = "ok"
    reason: str | None = None
    output: list[ChainStep] = Field(default_factory=list)
