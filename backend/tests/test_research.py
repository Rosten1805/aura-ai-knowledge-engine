from app.models.research import ResearchResponse


def test_research_returns_report_with_subquestions(client):
    response = client.post("/api/v1/research", json={"question": "¿Qué cubre la póliza?"})

    assert response.status_code == 200
    body = response.json()
    assert body["has_sufficient_evidence"] is True
    assert len(body["sub_questions"]) >= 1
    assert body["report"]


def test_research_can_scope_to_documents(client):
    response = client.post(
        "/api/v1/research",
        json={"question": "¿Qué cubre la póliza?", "document_ids": ["doc-1"]},
    )

    assert response.status_code == 200


def test_research_rejects_empty_question(client):
    response = client.post("/api/v1/research", json={"question": ""})

    assert response.status_code == 422


def test_research_reports_insufficient_evidence(client, fake_research):
    fake_research.response = ResearchResponse(
        question="¿Cuál es la capital de Marte?",
        sub_questions=["¿Cuál es la capital de Marte?"],
        findings=[],
        report="No he encontrado evidencia suficiente en los documentos indexados.",
        has_sufficient_evidence=False,
    )

    response = client.post("/api/v1/research", json={"question": "¿Cuál es la capital de Marte?"})

    assert response.status_code == 200
    assert response.json()["has_sufficient_evidence"] is False
