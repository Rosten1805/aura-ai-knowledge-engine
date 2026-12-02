import requests

from app.models.documents import DocumentStatus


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


def test_create_upload_url_returns_presigned_put(client):
    body = _create_upload_url(client)

    assert body["document_id"]
    assert body["s3_key"].startswith(f"documents/{body['document_id']}/original")
    assert body["upload_url"].startswith("http")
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
    # Simula la subida real del binario que haría el navegador vía la URL prefirmada.
    put_response = requests.put(body["upload_url"], data=b"contenido de prueba")
    assert put_response.status_code == 200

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
