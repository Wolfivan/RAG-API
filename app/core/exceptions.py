"""Excepciones de dominio del sistema RAG."""
from __future__ import annotations

# stdlib
from typing import Any


class RAGError(Exception):
    """Base para errores del sistema RAG."""


class DatabaseError(RAGError):
    """Lanzada cuando una operación de base de datos falla."""


class ConversationNotFoundError(RAGError):
    """Lanzada cuando no se encuentra una conversación."""


class LLMProviderError(RAGError):
    """Lanzada cuando Gemini u Ollama fallan."""


class DocumentIngestionError(RAGError):
    """Lanzada cuando un PDF en /data no puede ser procesado."""
