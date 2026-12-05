from pydantic import BaseModel, Field

from app.models.chat import Source


class CompareRequest(BaseModel):
    document_ids: list[str] = Field(..., min_length=2, max_length=5)


class DifferencePoint(BaseModel):
    topic: str
    details: str


class CompareResponse(BaseModel):
    document_ids: list[str]
    summary: str
    similarities: list[str]
    differences: list[DifferencePoint]
    sources: list[Source]
    has_sufficient_evidence: bool
