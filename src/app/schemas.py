# src/app/schemas.py
# App/domain output schemas.
# Keep domain-specific structures in src, not in core.

from pydantic import BaseModel, Field


class ResearchFinding(BaseModel):
    title: str
    url: str | None = None
    content: str | None = None


class ResearchOutput(BaseModel):
    status: str = "ok"
    reason: str | None = None
    output: list[ResearchFinding] = Field(default_factory=list)


class AnalystItem(BaseModel):
    topic: str
    assessment: str
    evidence: str | None = None
    confidence: str | None = None


class AnalystOutput(BaseModel):
    status: str = "ok"
    reason: str | None = None
    output: list[AnalystItem] = Field(default_factory=list)
