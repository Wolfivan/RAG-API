"""API Layer — Endpoint POST /chat."""
from __future__ import annotations

# stdlib
import logging

# terceros
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession

# locales
from app.core.exceptions import ConversationNotFoundError, DatabaseError, LLMProviderError
from app.database.connection import get_session
from app.database.vector_store import VectorStore
from app.models.chat import ChatRequest, ChatResponse
from app.services.chat_service import ChatService
from app.services.embedding_service import EmbeddingProvider, get_embedding_provider
from app.services.llm_service import LLMProvider, get_llm_provider

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/chat", tags=["Chat"])

# Singletons para inyeccion de dependencias
_vector_store: VectorStore | None = None
_embedding_provider: EmbeddingProvider | None = None
_llm_provider: LLMProvider | None = None
_chat_service: ChatService | None = None


def get_vector_store() -> VectorStore:
    global _vector_store
    if _vector_store is None:
        from app.core.config import settings
        _vector_store = VectorStore(settings.collection_name)
    return _vector_store


def get_chat_service() -> ChatService:
    global _chat_service, _vector_store, _embedding_provider, _llm_provider
    if _chat_service is None:
        vs = get_vector_store()
        ep = get_embedding_provider()
        llm = get_llm_provider()
        _chat_service = ChatService(vector_store=vs, embedding_provider=ep, llm_provider=llm)
    return _chat_service


@router.post("", response_model=ChatResponse)
async def chat(
    request: ChatRequest,
    session: AsyncSession = Depends(get_session),
    chat_service: ChatService = Depends(get_chat_service),
) -> ChatResponse:
    """Procesa un mensaje del usuario: recupera contexto, historial y genera respuesta con IA."""
    try:
        return await chat_service.process_message(request, session)
    except LLMProviderError as exc:
        raise HTTPException(status_code=503, detail=str(exc))
    except ConversationNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc))
    except DatabaseError as exc:
        raise HTTPException(status_code=500, detail=str(exc))
    except Exception as exc:
        logger.exception("Error no esperado en /chat: %s", exc)
        raise HTTPException(status_code=500, detail=f"Error interno del servidor: {exc}")
