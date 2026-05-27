"""Repositorio de operaciones contra PostgreSQL."""
from __future__ import annotations

# stdlib
import logging
import uuid
from datetime import datetime, timezone

# terceros
from sqlalchemy import and_, select
from sqlalchemy.ext.asyncio import AsyncSession

# locales
from app.core.exceptions import ConversationNotFoundError, DatabaseError
from app.database.models import Conversation, Message

logger = logging.getLogger(__name__)


async def create_conversation(
    session: AsyncSession,
    user_id: str,
    eds_id: str,
) -> Conversation:
    """Crea una nueva conversación y la persiste."""
    try:
        conv = Conversation(
            user_id=user_id,
            eds_id=eds_id,
        )
        session.add(conv)
        await session.commit()
        await session.refresh(conv)
        logger.info("Conversacion creada: id=%s user=%s eds=%s", conv.id, user_id, eds_id)
        return conv
    except Exception as exc:
        await session.rollback()
        logger.error("Error creando conversacion: %s", exc)
        raise DatabaseError(f"No se pudo crear la conversación: {exc}") from exc


async def save_message(
    session: AsyncSession,
    conversation_id: uuid.UUID,
    role: str,
    content: str,
    user_id: str,
    eds_id: str,
) -> Message:
    """Persiste un mensaje en la base de datos."""
    try:
        msg = Message(
            conversation_id=conversation_id,
            role=role,
            content=content,
            user_id=user_id,
            eds_id=eds_id,
        )
        session.add(msg)

        conv = await session.get(Conversation, conversation_id)
        if conv:
            conv.updated_at = datetime.now(timezone.utc)

        await session.commit()
        await session.refresh(msg)
        logger.info("Mensaje guardado: conv=%s role=%s", conversation_id, role)
        return msg
    except Exception as exc:
        await session.rollback()
        logger.error("Error guardando mensaje en conv=%s: %s", conversation_id, exc)
        raise DatabaseError(f"No se pudo guardar el mensaje: {exc}") from exc


async def get_conversation_history(
    session: AsyncSession,
    conversation_id: uuid.UUID,
    limit: int = 10,
) -> list[Message]:
    """Recupera los últimos N mensajes de una conversación ordenados por fecha."""
    try:
        conv = await session.get(Conversation, conversation_id)
        if not conv:
            raise ConversationNotFoundError(
                f"Conversación {conversation_id} no encontrada"
            )

        stmt = (
            select(Message)
            .where(Message.conversation_id == conversation_id)
            .order_by(Message.created_at.asc())
            .limit(limit)
        )
        result = await session.execute(stmt)
        messages = list(result.scalars().all())
        logger.info("Historial recuperado: conv=%s (%d mensajes)", conversation_id, len(messages))
        return messages
    except ConversationNotFoundError:
        raise
    except Exception as exc:
        raise DatabaseError(f"No se pudo recuperar el historial: {exc}") from exc


async def get_conversation_by_id(
    session: AsyncSession,
    conversation_id: uuid.UUID,
) -> Conversation | None:
    """Retorna una conversación por su ID, o None si no existe."""
    try:
        return await session.get(Conversation, conversation_id)
    except Exception as exc:
        raise DatabaseError(
            f"No se pudo recuperar la conversación: {exc}"
        ) from exc


async def list_conversations_by_user(
    session: AsyncSession,
    user_id: str,
    eds_id: str | None = None,
    start_date: datetime | None = None,
    end_date: datetime | None = None,
) -> list[Conversation]:
    """Lista conversaciones de un usuario con filtros opcionales."""
    try:
        filters = [Conversation.user_id == user_id]
        if eds_id is not None:
            filters.append(Conversation.eds_id == eds_id)
        if start_date is not None:
            filters.append(Conversation.created_at >= start_date)
        if end_date is not None:
            filters.append(Conversation.created_at <= end_date)

        stmt = (
            select(Conversation)
            .where(and_(*filters))
            .order_by(Conversation.created_at.desc())
        )
        result = await session.execute(stmt)
        return list(result.scalars().all())
    except Exception as exc:
        raise DatabaseError(
            f"No se pudieron listar las conversaciones: {exc}"
        ) from exc
