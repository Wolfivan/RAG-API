"""Schemas Pydantic para los endpoints de chat."""
from __future__ import annotations

# stdlib
import uuid
from datetime import datetime

# terceros
from pydantic import BaseModel, Field


class ChatRequest(BaseModel):
    """Payload del endpoint POST /chat."""

    message: str = Field(..., min_length=1, description="Mensaje del usuario")
    user_id: str = Field(..., min_length=1, description="Identificador del usuario")
    eds_id: str = Field(..., min_length=1, description="Estación de Servicio (EDS)")
    conversation_id: uuid.UUID | None = Field(
        None, description="ID de conversación existente (opcional)"
    )


class MessageResponse(BaseModel):
    """Representa un mensaje individual en la respuesta."""

    id: uuid.UUID
    conversation_id: uuid.UUID
    role: str
    content: str
    user_id: str
    eds_id: str
    created_at: datetime

    model_config = {"from_attributes": True}


class ChatResponse(BaseModel):
    """Respuesta del endpoint POST /chat."""

    response: str
    conversation_id: uuid.UUID


class SessionSummary(BaseModel):
    """Resumen de una conversacion para listados."""

    id: uuid.UUID
    user_id: str
    eds_id: str
    created_at: datetime
    updated_at: datetime


class SessionsResponse(BaseModel):
    """Respuesta del endpoint GET /sessions/{user_id}."""

    sessions: list[SessionSummary]


class HistoryResponse(BaseModel):
    """Respuesta del endpoint GET /history/{conversation_id}."""

    conversation_id: uuid.UUID
    messages: list[MessageResponse]
