import base64
import json

import requests

from app.models.documents import DocumentStatus
from app.services.storage import S3DocumentStore

from .conftest import TEST_BUCKET


def _create_upload_url(client, filename="informe.pdf", content_type="application/pdf"):
    response = client.post(
        "/api/v1/documents/upload-url",
        json={"filename": filename, "content_type": content_type},
    )
    assert response.status_code == 200
    return response.json()


def test_create_upload_url_rejects_unsupported_extension(client):
    response = client.post(
        "/api/v1/documents/upload-url",
        json={"filename": "virus.exe", "content_type": "application/octet-stream"},
    )

    assert response.status_code == 400


def test_create_upload_url_returns_presigned_post(client):
    body = _create_upload_url(client)

    assert body["document_id"]
    assert body["s3_key"].startswith(f"documents/{body['document_id']}/original")
    assert body["upload_url"].startswith("http")
    assert "policy" in body["upload_fields"]
    assert body["expires_in"] == 900


def test_list_documents_starts_empty(client):
    response = client.get("/api/v1/documents")

    assert response.status_code == 200
    assert response.json() == {"documents": []}


def test_uploaded_document_appears_pending_in_list(client):
    body = _create_upload_url(client)

    response = client.get("/api/v1/documents")

    documents = response.json()["documents"]
    assert len(documents) == 1
    assert documents[0]["document_id"] == body["document_id"]
    assert documents[0]["status"] == "PENDING"


def test_ingest_before_upload_is_rejected(client):
    body = _create_upload_url(client)

    response = client.post(f"/api/v1/documents/{body['document_id']}/ingest")

    assert response.status_code == 409


def test_ingest_unknown_document_returns_404(client):
    response = client.post("/api/v1/documents/unknown-id/ingest")

    assert response.status_code == 404


def test_ingest_after_upload_moves_to_indexing_then_indexed(client, fake_rag):
    body = _create_upload_url(client)
    # Simula la subida real del binario que haría el navegador vía el POST prefirmado.
    post_response = requests.post(
        body["upload_url"],
        data=body["upload_fields"],
        files={"file": ("informe.pdf", b"contenido de prueba")},
    )
    assert post_response.status_code in (200, 201, 204)

    ingest_response = client.post(f"/api/v1/documents/{body['document_id']}/ingest")
    assert ingest_response.status_code == 200
    assert ingest_response.json()["status"] == "INDEXING"

    documents = client.get("/api/v1/documents").json()["documents"]
    assert documents[0]["status"] == "INDEXING"

    job_id = ingest_response.json()["ingestion_job_id"]
    fake_rag.ingestion_jobs[job_id] = DocumentStatus.INDEXED

    documents = client.get("/api/v1/documents").json()["documents"]
    assert documents[0]["status"] == "INDEXED"


def test_delete_removes_document(client):
    body = _create_upload_url(client)

    delete_response = client.delete(f"/api/v1/documents/{body['document_id']}")
    assert delete_response.status_code == 204

    documents = client.get("/api/v1/documents").json()["documents"]
    assert documents == []


def test_delete_unknown_document_returns_404(client):
    response = client.delete("/api/v1/documents/unknown-id")

    assert response.status_code == 404


def test_presigned_post_policy_enforces_the_configured_size_limit(s3_client):
    # moto no valida las condiciones de la política de un POST prefirmado
    # (a diferencia de S3 real), así que se comprueba que la política firmada
    # que generamos sí incluye el límite, en vez de confiar en que moto lo rechace.
    limited_store = S3DocumentStore(
        s3_client=s3_client,
        bucket=TEST_BUCKET,
        presigned_url_expires_seconds=900,
        max_upload_size_mb=1,
    )

    _, _, upload_fields, _ = limited_store.create_upload_url(
        filename="grande.pdf", content_type="application/pdf"
    )

    policy = json.loads(base64.b64decode(upload_fields["policy"]))
    conditions = policy["conditions"]
    size_condition = next(
        c for c in conditions if isinstance(c, list) and c[0] == "content-length-range"
    )

    assert size_condition == ["content-length-range", 1, 1024 * 1024]
