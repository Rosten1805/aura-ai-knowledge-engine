from fastapi import APIRouter, Depends

from app.deps import get_research_engine
from app.models.research import ResearchRequest, ResearchResponse
from app.services.research import DeepResearchEngine

router = APIRouter(prefix="/api/v1", tags=["research"])


@router.post("/research", response_model=ResearchResponse)
def deep_research(
    request: ResearchRequest, engine: DeepResearchEngine = Depends(get_research_engine)
) -> ResearchResponse:
    return engine.research(question=request.question, document_ids=request.document_ids)
