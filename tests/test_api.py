"""API endpoint tests. The RAG pipeline and ingestion are patched — no network calls."""
from backend import document_processor, main, rag_pipeline


def fake_answer(answered=True):
    def _ask(question):
        if answered:
            return {"answer": f"Answer to {question} [policy.pdf]", "sources": ["policy.pdf"],
                    "response_time_ms": 1200.0, "was_answered": True}
        return {"answer": rag_pipeline.NOT_FOUND_MESSAGE, "sources": [],
                "response_time_ms": 800.0, "was_answered": False}
    return _ask


def test_health(client):
    r = client.get("/health")
    assert r.status_code == 200
    assert r.json()["status"] == "healthy"
    assert r.json()["ai_configured"] is True


def test_chat_logs_conversation_and_kpis(client, monkeypatch):
    monkeypatch.setattr(rag_pipeline, "ask_question", fake_answer(True))
    r = client.post("/chat", json={"question": "Leave policy?", "session_id": "s1"})
    assert r.status_code == 200
    body = r.json()
    assert body["sources"] == ["policy.pdf"] and body["conversation_id"] == 1

    monkeypatch.setattr(rag_pipeline, "ask_question", fake_answer(False))
    client.post("/chat", json={"question": "Unknown thing?", "session_id": "s2"})

    kpis = client.get("/analytics/kpis").json()
    assert kpis["total_conversations"] == 2
    assert kpis["unique_sessions"] == 2
    assert kpis["resolution_rate"] == 50.0
    assert kpis["avg_response_time_ms"] == 1000
    assert kpis["documents_cited"] == 1


def test_rating(client, monkeypatch):
    monkeypatch.setattr(rag_pipeline, "ask_question", fake_answer(True))
    cid = client.post("/chat", json={"question": "Q"}).json()["conversation_id"]

    assert client.post("/analytics/rate", json={"conversation_id": cid, "score": 4}).status_code == 200
    assert client.get("/analytics/kpis").json()["avg_quality_score"] == 4.0
    assert client.post("/analytics/rate", json={"conversation_id": 999, "score": 4}).status_code == 404
    assert client.post("/analytics/rate", json={"conversation_id": cid, "score": 9}).status_code == 422


def test_empty_question_rejected(client):
    assert client.post("/chat", json={"question": ""}).status_code == 422


def test_pipeline_failure_returns_502(client, monkeypatch):
    def boom(_):
        raise RuntimeError("OpenAI down")
    monkeypatch.setattr(rag_pipeline, "ask_question", boom)
    r = client.post("/chat", json={"question": "Q"})
    assert r.status_code == 502 and "OpenAI down" in r.json()["detail"]


def test_missing_keys_returns_503(client, monkeypatch):
    monkeypatch.setattr(main.settings, "google_api_key", "")
    assert client.post("/chat", json={"question": "Q"}).status_code == 503


def test_upload_and_list_documents(client, monkeypatch):
    monkeypatch.setattr(document_processor, "process_document", lambda b, name: 7)
    r = client.post("/documents/upload", files={"file": ("handbook.pdf", b"%PDF-fake")})
    assert r.status_code == 200 and r.json()["chunks_created"] == 7

    docs = client.get("/documents").json()
    assert [d["filename"] for d in docs] == ["handbook.pdf"]
    assert client.get("/analytics/kpis").json()["documents_indexed"] == 1


def test_upload_unsupported_type_returns_400(client):
    r = client.post("/documents/upload", files={"file": ("photo.png", b"\x89PNG")})
    assert r.status_code == 400


def test_trends_and_top_questions(client, monkeypatch):
    monkeypatch.setattr(rag_pipeline, "ask_question", fake_answer(True))
    for _ in range(3):
        client.post("/chat", json={"question": "Leave policy?"})
    monkeypatch.setattr(rag_pipeline, "ask_question", fake_answer(False))
    client.post("/chat", json={"question": "Parking rules?"})

    trends = client.get("/analytics/trends", params={"days": 7}).json()
    assert len(trends) == 7
    assert trends[-1]["conversations"] == 4 and trends[-1]["resolution_rate"] == 75.0

    q = client.get("/analytics/top-questions").json()
    assert q["top_questions"][0] == {"question": "leave policy?", "count": 3}
    assert q["knowledge_gaps"] == [{"question": "parking rules?", "count": 1}]

    usage = client.get("/analytics/source-usage").json()
    assert usage == [{"document": "policy.pdf", "citations": 3}]


def test_demo_mode_locks_uploads_and_rate_limits(client, monkeypatch):
    monkeypatch.setattr(main.settings, "demo_mode", True)
    monkeypatch.setattr(main.settings, "demo_questions_per_session", 2)
    monkeypatch.setattr(main, "limiter", main.RateLimiter())
    monkeypatch.setattr(rag_pipeline, "ask_question", fake_answer(True))

    r = client.post("/documents/upload", files={"file": ("a.md", b"text")})
    assert r.status_code == 403
    assert client.get("/health").json()["demo_mode"] is True

    codes = [client.post("/chat", json={"question": "Q", "session_id": "s"}).status_code
             for _ in range(3)]
    assert codes == [200, 200, 429]
    # Another session still has its own allowance
    assert client.post("/chat", json={"question": "Q", "session_id": "t"}).status_code == 200


def test_postgres_url_gets_driver():
    from backend.config import Settings
    s = Settings(_env_file=None, database_url="postgres://u:p@host/db")
    assert s.sqlalchemy_url == "postgresql+psycopg://u:p@host/db"
    assert Settings(_env_file=None).sqlalchemy_url.startswith("sqlite")
