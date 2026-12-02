from botocore.exceptions import ClientError, ParamValidationError

from app.deps import get_document_store, get_rag_engine
from app.main import app


class BrokenDocumentStore:
    expires_in = 900

    def list_documents(self):
        raise ClientError(
            {"Error": {"Code": "AccessDenied", "Message": "nope"}}, "ListObjectsV2"
        )


class MisconfiguredRAGEngine:
    """Reproduces what happens when BEDROCK_KNOWLEDGE_BASE_ID is unset: botocore
    rejects the request client-side (BotoCoreError), before any network call."""

    def ask(self, question, document_ids):
        raise ParamValidationError(report="Invalid length for parameter knowledgeBaseId")


def test_aws_client_error_is_translated_to_502_without_leaking_detail(client):
    app.dependency_overrides[get_document_store] = BrokenDocumentStore
    try:
        response = client.get("/api/v1/documents")
    finally:
        app.dependency_overrides.pop(get_document_store, None)

    assert response.status_code == 502
    body = response.json()
    assert "AccessDenied" not in body["detail"]
    assert "ListObjectsV2" not in body["detail"]


def test_botocore_client_side_error_is_also_translated_to_502(client):
    app.dependency_overrides[get_rag_engine] = MisconfiguredRAGEngine
    try:
        response = client.post("/api/v1/chat", json={"question": "hola"})
    finally:
        app.dependency_overrides.pop(get_rag_engine, None)

    assert response.status_code == 502
    assert "knowledgeBaseId" not in response.json()["detail"]
