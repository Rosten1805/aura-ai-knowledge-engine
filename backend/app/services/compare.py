from typing import Protocol

from langchain_core.prompts import ChatPromptTemplate
from pydantic import BaseModel, Field

from app.models.chat import Source
from app.models.compare import CompareResponse, DifferencePoint
from app.services.rag import RAGEngine

_SUMMARY_QUESTION = (
    "Resume los puntos clave de este documento: alcance, condiciones, "
    "cifras y cláusulas relevantes."
)

_INSUFFICIENT_EVIDENCE_MESSAGE = (
    "No he encontrado evidencia suficiente en los documentos indicados "
    "para compararlos con confianza."
)

_COMPARE_PROMPT = ChatPromptTemplate.from_messages(
    [
        (
            "system",
            "Eres un analista que compara documentos a partir de resúmenes ya "
            "extraídos de cada uno. Responde siempre en español, basándote solo "
            "en los resúmenes proporcionados.",
        ),
        (
            "human",
            "Resúmenes por documento:\n\n{summaries}\n\n"
            "Identifica las similitudes y diferencias relevantes entre estos documentos.",
        ),
    ]
)


class _ComparisonResult(BaseModel):
    summary: str = Field(description="Resumen general de la comparación, 2-3 frases.")
    similarities: list[str] = Field(description="Puntos en los que los documentos coinciden.")
    differences: list[DifferencePoint] = Field(
        description="Puntos en los que los documentos difieren, con el tema y el detalle."
    )


class DocumentCompareEngine(Protocol):
    def compare(self, document_ids: list[str]) -> CompareResponse: ...


class LangChainDocumentCompareEngine:
    """Compara documentos ya indexados encadenando una llamada RAG por
    documento (resumen) con una síntesis final estructurada — el caso de
    orquestación multi-documento que justifica usar LangChain en vez de
    boto3 directo aquí (ARCHITECTURE.md §1), a diferencia de Smart Chat."""

    def __init__(self, rag_engine: RAGEngine, chat_model) -> None:
        self._rag = rag_engine
        self._compare = _COMPARE_PROMPT | chat_model.with_structured_output(_ComparisonResult)

    def compare(self, document_ids: list[str]) -> CompareResponse:
        per_document = {
            document_id: self._rag.ask(question=_SUMMARY_QUESTION, document_ids=[document_id])
            for document_id in document_ids
        }

        with_evidence = {
            document_id: response
            for document_id, response in per_document.items()
            if response.has_sufficient_evidence
        }

        if not with_evidence:
            return CompareResponse(
                document_ids=document_ids,
                summary=_INSUFFICIENT_EVIDENCE_MESSAGE,
                similarities=[],
                differences=[],
                sources=[],
                has_sufficient_evidence=False,
            )

        sources: list[Source] = [
            source for response in with_evidence.values() for source in response.sources
        ]
        summaries = "\n\n".join(
            f"- Documento {document_id}: {response.answer}"
            for document_id, response in with_evidence.items()
        )
        result: _ComparisonResult = self._compare.invoke({"summaries": summaries})

        return CompareResponse(
            document_ids=document_ids,
            summary=result.summary,
            similarities=result.similarities,
            differences=result.differences,
            sources=sources,
            has_sufficient_evidence=True,
        )
