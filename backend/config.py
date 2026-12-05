"""Central application settings, loaded from environment variables / .env."""
from typing import Literal

from pydantic_settings import BaseSettings, SettingsConfigDict

# Default models and embedding sizes per provider. Each provider's embeddings live in
# their own Pinecone index, because vectors from different models are not comparable.
PROVIDER_DEFAULTS = {
    # Flash-Lite: grounded extraction needs no heavy reasoning, and on the free tier it answered
    # in ~2-5 s vs 15-60 s for the full Flash "thinking" models, with the same accuracy.
    "gemini": {"chat": "gemini-flash-lite-latest", "embedding": "gemini-embedding-001", "dim": 768},
    "openai": {"chat": "gpt-4o-mini", "embedding": "text-embedding-3-small", "dim": 1536},
}


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    # Which AI provider powers chat + embeddings: "gemini" (free tier) or "openai" (paid).
    llm_provider: Literal["gemini", "openai"] = "gemini"

    # Secrets (empty defaults let the API boot and tests run without keys;
    # endpoints that need them return a clear 503 instead of crashing).
    google_api_key: str = ""
    openai_api_key: str = ""
    pinecone_api_key: str = ""

    # Optional overrides — leave empty to use the provider defaults above.
    chat_model_override: str = ""
    embedding_model_override: str = ""
    pinecone_index_name: str = ""

    pinecone_cloud: str = "aws"
    pinecone_region: str = "us-east-1"

    # App behaviour
    app_name: str = "Enterprise AI Chatbot Platform"
    database_url: str = "sqlite:///./chatbot.db"
    max_tokens: int = 1000
    temperature: float = 0.1
    chunk_size: int = 500
    chunk_overlap: int = 50
    top_k_results: int = 4
    max_upload_mb: int = 20

    # Public demo hosting (see docs/deployment.md)
    demo_mode: bool = False            # read-only knowledge base + per-session rate limits
    seed_sample_docs: bool = False     # index data/sample_docs on startup (idempotent)
    demo_questions_per_session: int = 15   # per hour, per chat session
    demo_questions_global: int = 200       # per hour, across all visitors

    @property
    def sqlalchemy_url(self) -> str:
        """Hosted Postgres (e.g. Neon) hands out postgres:// URLs; SQLAlchemy needs a driver name."""
        url = self.database_url
        for prefix in ("postgres://", "postgresql://"):
            if url.startswith(prefix):
                return "postgresql+psycopg://" + url[len(prefix):]
        return url

    @property
    def chat_model(self) -> str:
        return self.chat_model_override or PROVIDER_DEFAULTS[self.llm_provider]["chat"]

    @property
    def embedding_model(self) -> str:
        return self.embedding_model_override or PROVIDER_DEFAULTS[self.llm_provider]["embedding"]

    @property
    def embedding_dimension(self) -> int:
        return PROVIDER_DEFAULTS[self.llm_provider]["dim"]

    @property
    def index_name(self) -> str:
        return self.pinecone_index_name or f"enterprise-chatbot-{self.llm_provider}"

    @property
    def provider_api_key(self) -> str:
        return self.google_api_key if self.llm_provider == "gemini" else self.openai_api_key

    @property
    def missing_keys(self) -> list[str]:
        missing = []
        if not self.provider_api_key:
            missing.append("GOOGLE_API_KEY" if self.llm_provider == "gemini" else "OPENAI_API_KEY")
        if not self.pinecone_api_key:
            missing.append("PINECONE_API_KEY")
        return missing

    @property
    def ai_configured(self) -> bool:
        return not self.missing_keys


settings = Settings()
