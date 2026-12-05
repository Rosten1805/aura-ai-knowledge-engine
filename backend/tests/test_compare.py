from app.models.compare import CompareResponse


def test_compare_returns_structured_comparison(client):
    response = client.post("/api/v1/compare", json={"document_ids": ["doc-1", "doc-2"]})

    assert response.status_code == 200
    body = response.json()
    assert body["has_sufficient_evidence"] is True
    assert body["differences"][0]["topic"] == "Cobertura"
    assert body["similarities"]


def test_compare_rejects_single_document(client):
    response = client.post("/api/v1/compare", json={"document_ids": ["doc-1"]})

    assert response.status_code == 422


def test_compare_reports_insufficient_evidence(client, fake_compare):
    fake_compare.response = CompareResponse(
        document_ids=["doc-1", "doc-2"],
        summary="No he encontrado evidencia suficiente en los documentos indicados.",
        similarities=[],
        differences=[],
        sources=[],
        has_sufficient_evidence=False,
    )

    response = client.post("/api/v1/compare", json={"document_ids": ["doc-1", "doc-2"]})

    assert response.status_code == 200
    body = response.json()
    assert body["has_sufficient_evidence"] is False
    assert body["differences"] == []
