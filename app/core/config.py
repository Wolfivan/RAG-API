"""Configuración centralizada desde variables de entorno."""
from __future__ import annotations

# terceros
from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    """Lee valores de .env o variables del sistema."""

    gemini_api_key: str = ""
    postgres_user: str = "admin"
    postgres_password: str = "admin_pass"
    postgres_db: str = "ai_support_db"
    postgres_url: str = "postgresql+asyncpg://admin:admin_pass@localhost:5432/ai_support_db"
    qdrant_url: str = "http://localhost:6333"
    use_ollama: bool = False
    data_dir: str = "./data"
    collection_name: str = "document_chunks"
    chunk_size: int = 1000
    chunk_overlap: int = 200
    embedding_model: str = "gemini-embedding-001"
    llm_model: str = "gemini-1.5-flash"
    ollama_model: str = "llama3"
    llm_temperature: float = 0.3
    max_retries: int = 3
    log_level: str = "INFO"
    log_dir: str = "./logs"
    system_prompt: str = (
        "Eres un asistente de soporte interno especializado. "
        "Responde basándote exclusivamente en la documentación interna proporcionada. "
        "Si no encuentras la respuesta en los documentos, indica claramente que "
        "no tienes información disponible en la documentación actual. "
        "No inventes ni asumas información que no esté en el contexto."
    )

    model_config = {"env_file": ".env", "env_file_encoding": "utf-8", "extra": "ignore"}


settings = Settings()
