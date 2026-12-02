from typing import Protocol

from app.models.chat import ChatResponse, Source
from app.models.documents import DocumentStatus

_INSUFFICIENT_EVIDENCE_MESSAGE = (
    "No he encontrado evidencia suficiente en los documentos indexados "
    "para responder a esta pregunta con confianza."
)

_INGESTION_JOB_STATUS_MAP = {
    "STARTING": DocumentStatus.INDEXING,
    "IN_PROGRESS": DocumentStatus.INDEXING,
    "COMPLETE": DocumentStatus.INDEXED,
    "FAILED": DocumentStatus.ERROR,
}


class RAGEngine(Protocol):
    def start_ingestion(self) -> str: ...

    def get_ingestion_status(self, ingestion_job_id: str) -> DocumentStatus: ...

    def ask(self, question: str, document_ids: list[str] | None) -> ChatResponse: ...


class BedrockRAGEngine:
    """Smart Chat RAG, backed by a Bedrock Knowledge Base (Retrieve + RetrieveAndGenerate)."""

    def __init__(
        self,
        agent_client,
        runtime_client,
        knowledge_base_id: str,
        data_source_id: str,
        model_arn: str,
        min_relevance_score: float,
        number_of_results: int = 5,
    ) -> None:
        self._agent = agent_client
        self._runtime = runtime_client
        self._kb_id = knowledge_base_id
        self._data_source_id = data_source_id
        self._model_arn = model_arn
        self._min_score = min_relevance_score
        self._number_of_results = number_of_results

    def start_ingestion(self) -> str:
        response = self._agent.start_ingestion_job(
            knowledgeBaseId=self._kb_id, dataSourceId=self._data_source_id
        )
        return response["ingestionJob"]["ingestionJobId"]

    def get_ingestion_status(self, ingestion_job_id: str) -> DocumentStatus:
        response = self._agent.get_ingestion_job(
            knowledgeBaseId=self._kb_id,
            dataSourceId=self._data_source_id,
            ingestionJobId=ingestion_job_id,
        )
        status = response["ingestionJob"]["status"]
        return _INGESTION_JOB_STATUS_MAP.get(status, DocumentStatus.INDEXING)

    def _retrieval_config(self, document_ids: list[str] | None) -> dict:
        config: dict = {"vectorSearchConfiguration": {"numberOfResults": self._number_of_results}}
        if document_ids:
            config["vectorSearchConfiguration"]["filter"] = {
                "in": {"key": "document_id", "value": document_ids}
            }
        return config

    def ask(self, question: str, document_ids: list[str] | None) -> ChatResponse:
        retrieval_config = self._retrieval_config(document_ids)

        retrieved = self._runtime.retrieve(
            knowledgeBaseId=self._kb_id,
            retrievalQuery={"text": question},
            retrievalConfiguration=retrieval_config,
        )
        relevant_results = [
            r for r in retrieved.get("retrievalResults", [])
            if r.get("score", 0) >= self._min_score
        ]
        if not relevant_results:
            return ChatResponse(
                answer=_INSUFFICIENT_EVIDENCE_MESSAGE, sources=[], has_sufficient_evidence=False
            )

        generation = self._runtime.retrieve_and_generate(
            input={"text": question},
            retrieveAndGenerateConfiguration={
                "type": "KNOWLEDGE_BASE",
                "knowledgeBaseConfiguration": {
                    "knowledgeBaseId": self._kb_id,
                    "modelArn": self._model_arn,
                    "retrievalConfiguration": retrieval_config,
                },
            },
        )

        # retrieve_and_generate no expone un score por cita; se usa el umbral
        # mínimo aplicado en la recuperación como cota inferior informativa.
        sources = [
            Source(
                document_id=ref.get("metadata", {}).get("document_id", "unknown"),
                excerpt=ref.get("content", {}).get("text", "")[:300],
                score=self._min_score,
            )
            for citation in generation.get("citations", [])
            for ref in citation.get("retrievedReferences", [])
        ]

        return ChatResponse(
            answer=generation["output"]["text"],
            sources=sources,
            has_sufficient_evidence=True,
        )
