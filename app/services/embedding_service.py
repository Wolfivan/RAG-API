"""Abstracción del proveedor de embeddings para el RAG."""
from __future__ import annotations

# stdlib
import logging
from abc import ABC, abstractmethod

# terceros
import httpx

# locales
from app.core.config import settings
from app.core.exceptions import LLMProviderError

logger = logging.getLogger(__name__)


class EmbeddingProvider(ABC):
    """Interfaz para generación de embeddings."""

    @abstractmethod
    async def generate_embedding(self, text: str) -> list[float]:
        """Genera un vector de embedding para el texto dado."""

    @abstractmethod
    def embedding_dimension(self) -> int:
        """Retorna la dimensión del vector generado."""


class GeminiEmbeddingProvider(EmbeddingProvider):
    """Genera embeddings usando REST directo a la API v1 de Google Gemini."""

    def __init__(self) -> None:
        if not settings.gemini_api_key:
            raise LLMProviderError("GEMINI_API_KEY no configurada")
        self._model = settings.embedding_model
        self._dims = 768

    async def generate_embedding(self, text: str) -> list[float]:
        try:
            url = f"https://generativelanguage.googleapis.com/v1/models/{self._model}:embedContent"
            headers = {"Content-Type": "application/json"}
            payload = {
                "model": f"models/{self._model}",
                "content": {"parts": [{"text": text}]},
                "outputDimensionality": 768,
            }
            async with httpx.AsyncClient(timeout=30) as client:
                response = await client.post(
                    url,
                    headers=headers,
                    params={"key": settings.gemini_api_key},
                    json=payload,
                )
                response.raise_for_status()
                data = response.json()
                return data["embedding"]["values"]
        except Exception as exc:
            raise LLMProviderError(f"Error generando embedding: {exc}") from exc

    def embedding_dimension(self) -> int:
        return self._dims


def get_embedding_provider() -> EmbeddingProvider:
    """Factory: retorna el proveedor según configuración."""
    if settings.use_ollama:
        logger.info("Usando proveedor de embeddings local (Ollama)")
        return OllamaEmbeddingProvider()
    logger.info("Usando proveedor de embeddings Gemini")
    return GeminiEmbeddingProvider()


class OllamaEmbeddingProvider(EmbeddingProvider):
    """Genera embeddings usando Ollama local."""

    def __init__(self) -> None:
        self._model = "nomic-embed-text"
        self._dimension = 768

    async def generate_embedding(self, text: str) -> list[float]:
        try:
            import httpx
            async with httpx.AsyncClient(timeout=30) as client:
                payload = {"model": self._model, "prompt": text}
                response = await client.post(
                    "http://localhost:11434/api/embeddings",
                    json=payload,
                )
                response.raise_for_status()
                return response.json()["embedding"]
        except Exception as exc:
            raise LLMProviderError(f"Error generando embedding (Ollama): {exc}") from exc

    def embedding_dimension(self) -> int:
        return self._dimension
