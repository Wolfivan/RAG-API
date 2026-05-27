"""API Layer — Endpoints de consulta de historial."""
from __future__ import annotations

# stdlib
import logging
import uuid
from datetime import datetime

# terceros
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.ext.asyncio import AsyncSession

# locales
from app.core.exceptions import ConversationNotFoundError, DatabaseError
from app.database.connection import get_session
from app.database.repository import (
    get_conversation_by_id,
    get_conversation_history,
    list_conversations_by_user,
)
from app.models.chat import HistoryResponse, SessionSummary, SessionsResponse

logger = logging.getLogger(__name__)

router = APIRouter(tags=["History"])


@router.get("/history/{conversation_id}", response_model=HistoryResponse)
async def get_history(
    conversation_id: uuid.UUID,
    user_id: str = Query(..., min_length=1, description="Valida pertenencia del usuario"),
    limit: int = Query(10, ge=1, le=100, description="Max mensajes"),
    session: AsyncSession = Depends(get_session),
) -> HistoryResponse:
    """Recupera el historial de mensajes de una conversacion."""
    try:
        conv = await get_conversation_by_id(session, conversation_id)
        if conv is None:
            raise HTTPException(
                status_code=404, detail=f"Conversacion {conversation_id} no encontrada"
            )
        if conv.user_id != user_id:
            raise HTTPException(
                status_code=403,
                detail="La conversacion no pertenece al usuario solicitante",
            )

        messages = await get_conversation_history(session, conversation_id, limit=limit)
        logger.info("Historia devuelta: conv=%s user=%s (%d msgs)", conversation_id, user_id, len(messages))
        return HistoryResponse(conversation_id=conversation_id, messages=messages)
    except ConversationNotFoundError:
        raise HTTPException(
            status_code=404, detail=f"Conversacion {conversation_id} no encontrada"
        )
    except HTTPException:
        raise
    except DatabaseError as exc:
        raise HTTPException(status_code=500, detail=str(exc))


@router.get("/sessions/{user_id}", response_model=SessionsResponse)
async def get_sessions(
    user_id: str,
    eds_id: str | None = Query(None, description="Filtrar por EDS"),
    start_date: datetime | None = Query(None, description="Desde (ISO8601)"),
    end_date: datetime | None = Query(None, description="Hasta (ISO8601)"),
    session: AsyncSession = Depends(get_session),
) -> SessionsResponse:
    """Lista las conversaciones de un usuario con filtros opcionales."""
    try:
        convs = await list_conversations_by_user(
            session,
            user_id=user_id,
            eds_id=eds_id,
            start_date=start_date,
            end_date=end_date,
        )
        summaries = [
            SessionSummary(
                id=c.id,
                user_id=c.user_id,
                eds_id=c.eds_id,
                created_at=c.created_at,
                updated_at=c.updated_at,
            )
            for c in convs
        ]
        return SessionsResponse(sessions=summaries)
    except DatabaseError as exc:
        raise HTTPException(status_code=500, detail=str(exc))
