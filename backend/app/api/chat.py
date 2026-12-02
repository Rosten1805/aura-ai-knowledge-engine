from fastapi import APIRouter, Depends

from app.deps import get_rag_engine
from app.models.chat import ChatRequest, ChatResponse
from app.services.rag import RAGEngine

router = APIRouter(prefix="/api/v1", tags=["chat"])


@router.post("/chat", response_model=ChatResponse)
def chat(
    request: ChatRequest, rag: RAGEngine = Depends(get_rag_engine)
) -> ChatResponse:
    return rag.ask(question=request.question, document_ids=request.document_ids)
