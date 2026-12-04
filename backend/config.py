"""Central application settings, loaded from environment variables / .env."""
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    # Secrets (empty defaults let the API boot and tests run without keys;
    # endpoints that need them return a clear 503 instead of crashing).
    openai_api_key: str = ""
    pinecone_api_key: str = ""
    pinecone_index_name: str = "enterprise-chatbot"
    pinecone_cloud: str = "aws"
    pinecone_region: str = "us-east-1"

    # Models
    llm_model: str = "gpt-4o-mini"
    embedding_model: str = "text-embedding-3-small"
    embedding_dimension: int = 1536

    # App behaviour
    app_name: str = "Enterprise AI Chatbot Platform"
    database_url: str = "sqlite:///./chatbot.db"
    max_tokens: int = 1000
    temperature: float = 0.1
    chunk_size: int = 500
    chunk_overlap: int = 50
    top_k_results: int = 4
    max_upload_mb: int = 20

    @property
    def ai_configured(self) -> bool:
        return bool(self.openai_api_key and self.pinecone_api_key)


settings = Settings()
