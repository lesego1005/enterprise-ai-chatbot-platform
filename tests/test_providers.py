"""Provider switching: settings resolve the right models, keys, index and LangChain classes."""
from langchain_google_genai import ChatGoogleGenerativeAI, GoogleGenerativeAIEmbeddings
from langchain_openai import ChatOpenAI, OpenAIEmbeddings

from backend import llm_providers, rag_pipeline
from backend.config import Settings


def make(**kw):
    base = {"google_api_key": "g", "openai_api_key": "o", "pinecone_api_key": "p"}
    return Settings(_env_file=None, **{**base, **kw})


def test_gemini_defaults():
    s = make(llm_provider="gemini")
    assert s.chat_model == "gemini-flash-lite-latest"
    assert s.embedding_model == "gemini-embedding-001"
    assert s.embedding_dimension == 768
    assert s.index_name == "enterprise-chatbot-gemini"
    assert s.provider_api_key == "g"


def test_openai_defaults():
    s = make(llm_provider="openai")
    assert s.chat_model == "gpt-4o-mini"
    assert s.embedding_dimension == 1536
    assert s.index_name == "enterprise-chatbot-openai"
    assert s.provider_api_key == "o"


def test_overrides():
    s = make(chat_model_override="gemini-x", pinecone_index_name="my-index")
    assert s.chat_model == "gemini-x" and s.index_name == "my-index"


def test_missing_keys_depend_on_provider():
    # Gemini needs no OpenAI key — the free setup is Google + Pinecone only.
    assert make(llm_provider="gemini", openai_api_key="").ai_configured is True
    assert make(llm_provider="gemini", google_api_key="").missing_keys == ["GOOGLE_API_KEY"]
    assert make(llm_provider="openai", openai_api_key="", pinecone_api_key="").missing_keys == [
        "OPENAI_API_KEY", "PINECONE_API_KEY"]


def test_factories_build_provider_classes(monkeypatch):
    monkeypatch.setattr(llm_providers, "settings", make(llm_provider="gemini"))
    assert isinstance(llm_providers.get_chat_model(), ChatGoogleGenerativeAI)
    emb = llm_providers.get_embeddings()
    assert isinstance(emb, GoogleGenerativeAIEmbeddings) and emb.output_dimensionality == 768

    monkeypatch.setattr(llm_providers, "settings", make(llm_provider="openai"))
    assert isinstance(llm_providers.get_chat_model(), ChatOpenAI)
    assert isinstance(llm_providers.get_embeddings(), OpenAIEmbeddings)


def test_rate_limit_maps_to_429(client, monkeypatch):
    def limited(_):
        raise RuntimeError("429 RESOURCE_EXHAUSTED: quota exceeded")
    monkeypatch.setattr(rag_pipeline, "ask_question", limited)
    r = client.post("/chat", json={"question": "Q"})
    assert r.status_code == 429 and "rate limit" in r.json()["detail"]


def test_health_reports_provider(client):
    h = client.get("/health").json()
    assert h["llm_provider"] == "gemini" and h["missing_keys"] == []
