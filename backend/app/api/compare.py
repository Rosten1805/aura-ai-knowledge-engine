from fastapi import APIRouter, Depends

from app.deps import get_compare_engine
from app.models.compare import CompareRequest, CompareResponse
from app.services.compare import DocumentCompareEngine

router = APIRouter(prefix="/api/v1", tags=["compare"])


@router.post("/compare", response_model=CompareResponse)
def compare_documents(
    request: CompareRequest, engine: DocumentCompareEngine = Depends(get_compare_engine)
) -> CompareResponse:
    return engine.compare(document_ids=request.document_ids)
