from typing import Protocol

from langchain_core.output_parsers import StrOutputParser
from langchain_core.prompts import ChatPromptTemplate
from pydantic import BaseModel, Field

from app.models.research import ResearchResponse, SubFinding
from app.services.rag import RAGEngine

_INSUFFICIENT_EVIDENCE_MESSAGE = (
    "No he encontrado evidencia suficiente en los documentos indexados "
    "para investigar esta pregunta con confianza."
)

_DECOMPOSE_PROMPT = ChatPromptTemplate.from_messages(
    [
        (
            "system",
            "Eres un asistente de investigación. Divide la pregunta del usuario en "
            "entre 2 y 5 subpreguntas concretas que, respondidas por separado, "
            "permitan construir una respuesta completa. Responde siempre en español.",
        ),
        ("human", "{question}"),
    ]
)

_SYNTHESIZE_PROMPT = ChatPromptTemplate.from_messages(
    [
        (
            "system",
            "Eres un asistente de investigación. A partir de los siguientes "
            "hallazgos parciales, redacta un informe coherente en español que "
            "responda a la pregunta original, integrando los hallazgos y "
            "señalando si alguno no tuvo evidencia suficiente.",
        ),
        ("human", "Pregunta original: {question}\n\nHallazgos:\n{findings}"),
    ]
)


class _SubQuestions(BaseModel):
    sub_questions: list[str] = Field(
        min_length=2,
        max_length=5,
        description="Subpreguntas concretas en las que se descompone la pregunta original.",
    )


class DeepResearchEngine(Protocol):
    def research(self, question: str, document_ids: list[str] | None) -> ResearchResponse: ...


class LangChainDeepResearchEngine:
    """Descompone una pregunta en subpreguntas, resuelve cada una con una
    llamada RAG independiente y sintetiza un informe final — la orquestación
    multi-llamada que justifica usar LangChain aquí (ARCHITECTURE.md §1), a
    diferencia de la única llamada RAG de Smart Chat."""

    def __init__(self, rag_engine: RAGEngine, chat_model) -> None:
        self._rag = rag_engine
        self._decompose = _DECOMPOSE_PROMPT | chat_model.with_structured_output(_SubQuestions)
        self._synthesize = _SYNTHESIZE_PROMPT | chat_model | StrOutputParser()

    def research(self, question: str, document_ids: list[str] | None) -> ResearchResponse:
        decomposition: _SubQuestions = self._decompose.invoke({"question": question})

        findings = [
            self._answer_sub_question(sub_question, document_ids)
            for sub_question in decomposition.sub_questions
        ]

        if not any(finding.has_sufficient_evidence for finding in findings):
            return ResearchResponse(
                question=question,
                sub_questions=decomposition.sub_questions,
                findings=findings,
                report=_INSUFFICIENT_EVIDENCE_MESSAGE,
                has_sufficient_evidence=False,
            )

        findings_text = "\n\n".join(
            f"- {finding.sub_question}\n  "
            f"{finding.answer if finding.has_sufficient_evidence else '(sin evidencia suficiente)'}"
            for finding in findings
        )
        report = self._synthesize.invoke({"question": question, "findings": findings_text})

        return ResearchResponse(
            question=question,
            sub_questions=decomposition.sub_questions,
            findings=findings,
            report=report,
            has_sufficient_evidence=True,
        )

    def _answer_sub_question(
        self, sub_question: str, document_ids: list[str] | None
    ) -> SubFinding:
        response = self._rag.ask(question=sub_question, document_ids=document_ids)
        return SubFinding(
            sub_question=sub_question,
            answer=response.answer,
            sources=response.sources,
            has_sufficient_evidence=response.has_sufficient_evidence,
        )
