import boto3
import pytest
from fastapi.testclient import TestClient
from moto import mock_aws

from app.deps import get_compare_engine, get_document_store, get_rag_engine, get_research_engine
from app.main import app
from app.models.chat import ChatResponse
from app.models.compare import CompareResponse, DifferencePoint
from app.models.documents import DocumentStatus
from app.models.research import ResearchResponse, SubFinding
from app.services.storage import S3DocumentStore

TEST_BUCKET = "aura-test-bucket"
TEST_REGION = "eu-west-1"


class FakeRAGEngine:
    """Stand-in for BedrockRAGEngine: moto doesn't support Bedrock, so Bedrock
    calls are faked at this seam instead, while S3 is exercised for real."""

    def __init__(self) -> None:
        self.ingestion_jobs: dict[str, DocumentStatus] = {}
        self.ask_response = ChatResponse(
            answer="Respuesta de prueba con evidencia suficiente.",
            sources=[],
            has_sufficient_evidence=True,
        )

    def start_ingestion(self) -> str:
        job_id = f"job-{len(self.ingestion_jobs) + 1}"
        self.ingestion_jobs[job_id] = DocumentStatus.INDEXING
        return job_id

    def get_ingestion_status(self, ingestion_job_id: str) -> DocumentStatus:
        return self.ingestion_jobs.get(ingestion_job_id, DocumentStatus.INDEXING)

    def ask(self, question: str, document_ids: list[str] | None) -> ChatResponse:
        return self.ask_response


@pytest.fixture
def fake_rag() -> FakeRAGEngine:
    return FakeRAGEngine()


class FakeCompareEngine:
    """Stand-in for LangChainDocumentCompareEngine: las pruebas de la capa
    API no necesitan ejercitar la orquestación LangChain/Bedrock real."""

    def __init__(self) -> None:
        self.response = CompareResponse(
            document_ids=["doc-1", "doc-2"],
            summary="Resumen de prueba de la comparación.",
            similarities=["Ambos cubren el mismo periodo."],
            differences=[
                DifferencePoint(topic="Cobertura", details="El documento 1 cubre más riesgos.")
            ],
            sources=[],
            has_sufficient_evidence=True,
        )

    def compare(self, document_ids: list[str]) -> CompareResponse:
        return self.response


@pytest.fixture
def fake_compare() -> FakeCompareEngine:
    return FakeCompareEngine()


class FakeDeepResearchEngine:
    """Stand-in for LangChainDeepResearchEngine, mismo motivo que arriba."""

    def __init__(self) -> None:
        self.response = ResearchResponse(
            question="¿Qué cubre la póliza?",
            sub_questions=["¿Qué riesgos cubre?", "¿Qué exclusiones tiene?"],
            findings=[
                SubFinding(
                    sub_question="¿Qué riesgos cubre?",
                    answer="Cubre incendio y robo.",
                    sources=[],
                    has_sufficient_evidence=True,
                )
            ],
            report="Informe de prueba.",
            has_sufficient_evidence=True,
        )

    def research(self, question: str, document_ids: list[str] | None) -> ResearchResponse:
        return self.response


@pytest.fixture
def fake_research() -> FakeDeepResearchEngine:
    return FakeDeepResearchEngine()


@pytest.fixture
def s3_client():
    with mock_aws():
        client = boto3.client("s3", region_name=TEST_REGION)
        client.create_bucket(
            Bucket=TEST_BUCKET,
            CreateBucketConfiguration={"LocationConstraint": TEST_REGION},
        )
        yield client


@pytest.fixture
def document_store(s3_client) -> S3DocumentStore:
    return S3DocumentStore(
        s3_client=s3_client, bucket=TEST_BUCKET, presigned_url_expires_seconds=900
    )


@pytest.fixture
def client(document_store, fake_rag, fake_compare, fake_research):
    app.dependency_overrides[get_document_store] = lambda: document_store
    app.dependency_overrides[get_rag_engine] = lambda: fake_rag
    app.dependency_overrides[get_compare_engine] = lambda: fake_compare
    app.dependency_overrides[get_research_engine] = lambda: fake_research
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()
