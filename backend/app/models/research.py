from pydantic import BaseModel, Field

from app.models.chat import Source


class ResearchRequest(BaseModel):
    question: str = Field(..., min_length=1, max_length=2000)
    document_ids: list[str] | None = Field(
        default=None,
        description="Si se indica, restringe la investigación a estos documentos.",
    )


class SubFinding(BaseModel):
    sub_question: str
    answer: str
    sources: list[Source]
    has_sufficient_evidence: bool


class ResearchResponse(BaseModel):
    question: str
    sub_questions: list[str]
    findings: list[SubFinding]
    report: str
    has_sufficient_evidence: bool
