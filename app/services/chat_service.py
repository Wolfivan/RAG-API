"""Servicio de orquestación del flujo completo del chat RAG."""
from __future__ import annotations

# stdlib
import logging

# terceros
from sqlalchemy.ext.asyncio import AsyncSession

# locales
from app.core.config import settings
from app.core.exceptions import LLMProviderError
from app.database.repository import (
    create_conversation,
    get_conversation_by_id,
    get_conversation_history,
    save_message,
)
from app.database.vector_store import VectorStore, VectorStoreError
from app.models.chat import ChatRequest, ChatResponse
from app.services.embedding_service import EmbeddingProvider
from app.services.llm_service import LLMProvider

logger = logging.getLogger(__name__)


class ChatService:
    """Orquesta el flujo: historial -> busqueda semantica -> aumento de prompt -> LLM -> persistencia."""

    def __init__(
        self,
        vector_store: VectorStore,
        embedding_provider: EmbeddingProvider,
        llm_provider: LLMProvider,
    ) -> None:
        self._vector_store = vector_store
        self._embedding_provider = embedding_provider
        self._llm_provider = llm_provider

    async def process_message(
        self,
        request: ChatRequest,
        session: AsyncSession,
    ) -> ChatResponse:
        # 1. Obtener o crear conversacion
        conv = None
        if request.conversation_id:
            conv = await get_conversation_by_id(session, request.conversation_id)
        if conv is None:
            conv = await create_conversation(session, request.user_id, request.eds_id)

        # 2. Recuperar historial previo
        history = await get_conversation_history(session, conv.id, limit=10)

        # 3. Generar embedding de la pregunta y buscar contexto relevante en Qdrant
        context_parts: list[str] = []
        try:
            query_vector = await self._embedding_provider.generate_embedding(request.message)
            results = await self._vector_store.search(query_vector, limit=3)

            if results:
                logger.info(
                    "Busqueda Qdrant para '%s': %d resultado(s)",
                    request.message, len(results),
                )
                for i, r in enumerate(results, 1):
                    snippet = r["text"][:80].replace("\n", " ")
                    logger.info(
                        "  [%d] score=%.3f | %s | \"%s\"",
                        i, r["score"], r["source"], snippet,
                    )
            else:
                logger.info(
                    "Busqueda Qdrant para '%s': sin resultados relevantes",
                    request.message,
                )

            context_parts = [
                f"[Documento: {r['source']}]\n{r['text']}" for r in results
            ]
        except (LLMProviderError, VectorStoreError) as exc:
            logger.warning(
                "Error en busqueda semantica (continuando sin contexto): %s", exc
            )

        # 4. Construir prompt aumentado con sistema, contexto, historial y pregunta
        prompt = self._build_prompt(request.message, context_parts, history)

        # 5. Llamar al LLM
        try:
            response_text = await self._llm_provider.generate(prompt)
        except LLMProviderError:
            raise

        # 6. Persistir pregunta y respuesta
        await save_message(
            session,
            conv.id,
            "user",
            request.message,
            request.user_id,
            request.eds_id,
        )
        await save_message(
            session,
            conv.id,
            "assistant",
            response_text,
            request.user_id,
            request.eds_id,
        )

        # 7. Retornar respuesta
        return ChatResponse(response=response_text, conversation_id=conv.id)

    def _build_prompt(
        self,
        message: str,
        context_parts: list[str],
        history: list,
    ) -> str:
        """Construye el prompt final: sistema + contexto + historial + pregunta."""
        parts: list[str] = [settings.system_prompt]

        if context_parts:
            parts.append("\nContexto de documentos internos:")
            parts.extend(context_parts)

        if history:
            parts.append("\nHistorial de la conversacion:")
            for msg in history:
                label = "Usuario" if msg.role == "user" else "Asistente"
                parts.append(f"{label}: {msg.content}")

        parts.append(f"\nPregunta actual:\nUsuario: {message}")
        parts.append("\nRespuesta:")

        return "\n".join(parts)
