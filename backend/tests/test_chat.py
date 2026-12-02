from app.models.chat import ChatResponse, Source


def test_chat_returns_answer_with_evidence(client):
    response = client.post("/api/v1/chat", json={"question": "¿Qué cubre la póliza?"})

    assert response.status_code == 200
    body = response.json()
    assert body["has_sufficient_evidence"] is True
    assert body["answer"]


def test_chat_reports_insufficient_evidence(client, fake_rag):
    fake_rag.ask_response = ChatResponse(
        answer="No he encontrado evidencia suficiente.",
        sources=[],
        has_sufficient_evidence=False,
    )

    response = client.post("/api/v1/chat", json={"question": "¿Cuál es la capital de Marte?"})

    assert response.status_code == 200
    body = response.json()
    assert body["has_sufficient_evidence"] is False
    assert body["sources"] == []


def test_chat_can_scope_to_specific_documents(client, fake_rag):
    fake_rag.ask_response = ChatResponse(
        answer="Según el documento indicado...",
        sources=[Source(document_id="doc-1", excerpt="fragmento relevante", score=0.8)],
        has_sufficient_evidence=True,
    )

    response = client.post(
        "/api/v1/chat",
        json={"question": "Resume el documento", "document_ids": ["doc-1"]},
    )

    assert response.status_code == 200
    assert response.json()["sources"][0]["document_id"] == "doc-1"


def test_chat_rejects_empty_question(client):
    response = client.post("/api/v1/chat", json={"question": ""})

    assert response.status_code == 422
