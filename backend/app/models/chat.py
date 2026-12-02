from pydantic import BaseModel, Field


class ChatRequest(BaseModel):
    question: str = Field(..., min_length=1, max_length=2000)
    document_ids: list[str] | None = Field(
        default=None,
        description="Si se indica, restringe la recuperación a estos documentos.",
    )


class Source(BaseModel):
    document_id: str
    excerpt: str
    score: float


class ChatResponse(BaseModel):
    answer: str
    sources: list[Source]
    has_sufficient_evidence: bool
