"""Tests para la capa de persistencia de base de datos."""
from __future__ import annotations

# stdlib
import uuid
from datetime import timezone

# terceros
import pytest
import pytest_asyncio
from pydantic import ValidationError
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

# locales
from app.core.exceptions import ConversationNotFoundError, DatabaseError
from app.database.models import Base, Conversation
from app.models.chat import ChatRequest
from app.database.repository import (
    create_conversation,
    get_conversation_by_id,
    get_conversation_history,
    list_conversations_by_user,
    save_message,
)


@pytest_asyncio.fixture
async def db_session() -> AsyncSession:
    """Crea una base SQLite en memoria para cada test."""
    engine = create_async_engine("sqlite+aiosqlite://", echo=False)
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    session_factory = async_sessionmaker(
        engine, class_=AsyncSession, expire_on_commit=False
    )
    async with session_factory() as session:
        yield session

    await engine.dispose()


@pytest.mark.asyncio
async def test_create_conversation_returns_valid_object(db_session: AsyncSession) -> None:
    """Crea una conversación y verifica UUID y campos."""
    conv = await create_conversation(db_session, user_id="user_01", eds_id="eds_01")
    assert isinstance(conv.id, uuid.UUID)
    assert conv.user_id == "user_01"
    assert conv.eds_id == "eds_01"
    assert conv.created_at is not None


@pytest.mark.asyncio
async def test_save_and_retrieve_message(db_session: AsyncSession) -> None:
    """Guarda un mensaje y lo recupera por conversation_id."""
    conv = await create_conversation(db_session, user_id="user_01", eds_id="eds_01")
    msg = await save_message(
        db_session,
        conversation_id=conv.id,
        role="user",
        content="Hola, ¿cuál es el procedimiento?",
        user_id="user_01",
        eds_id="eds_01",
    )
    assert msg.role == "user"
    assert msg.content == "Hola, ¿cuál es el procedimiento?"

    history = await get_conversation_history(db_session, conv.id)
    assert len(history) == 1
    assert history[0].id == msg.id


@pytest.mark.asyncio
async def test_get_history_returns_ordered_messages(db_session: AsyncSession) -> None:
    """Los mensajes deben retornarse ordenados por created_at ascendente."""
    conv = await create_conversation(db_session, user_id="user_01", eds_id="eds_01")

    msg1 = await save_message(
        db_session, conv.id, "user", "Primero", "user_01", "eds_01"
    )
    msg2 = await save_message(
        db_session, conv.id, "assistant", "Respuesta", "user_01", "eds_01"
    )
    msg3 = await save_message(
        db_session, conv.id, "user", "Segundo", "user_01", "eds_01"
    )

    history = await get_conversation_history(db_session, conv.id, limit=10)
    assert len(history) == 3
    assert [m.content for m in history] == ["Primero", "Respuesta", "Segundo"]


@pytest.mark.asyncio
async def test_get_history_limit_works(db_session: AsyncSession) -> None:
    """El límite de mensajes debe respetarse."""
    conv = await create_conversation(db_session, user_id="user_01", eds_id="eds_01")
    for i in range(5):
        await save_message(
            db_session,
            conv.id,
            "user",
            f"Mensaje {i}",
            "user_01",
            "eds_01",
        )
    history = await get_conversation_history(db_session, conv.id, limit=3)
    assert len(history) == 3


@pytest.mark.asyncio
async def test_conversation_not_found_raises_error(db_session: AsyncSession) -> None:
    """Historial de conversación inexistente debe lanzar excepción."""
    fake_id = uuid.uuid4()
    with pytest.raises(ConversationNotFoundError):
        await get_conversation_history(db_session, fake_id)


@pytest.mark.asyncio
async def test_get_conversation_by_id_returns_none(db_session: AsyncSession) -> None:
    """get_conversation_by_id debe retornar None si no existe."""
    result = await get_conversation_by_id(db_session, uuid.uuid4())
    assert result is None


@pytest.mark.asyncio
async def test_list_conversations_by_user(db_session: AsyncSession) -> None:
    """Debe listar solo las conversaciones del usuario indicado."""
    await create_conversation(db_session, user_id="user_01", eds_id="eds_01")
    await create_conversation(db_session, user_id="user_01", eds_id="eds_02")
    await create_conversation(db_session, user_id="user_02", eds_id="eds_01")

    convs = await list_conversations_by_user(db_session, "user_01")
    assert len(convs) == 2

    convs2 = await list_conversations_by_user(db_session, "user_02")
    assert len(convs2) == 1


@pytest.mark.asyncio
async def test_save_message_updates_conversation_timestamp(
    db_session: AsyncSession,
) -> None:
    """Guardar un mensaje debe actualizar updated_at de la conversación."""
    conv = await create_conversation(db_session, user_id="user_01", eds_id="eds_01")
    original_updated = conv.updated_at

    await save_message(
        db_session, conv.id, "user", "Nuevo mensaje", "user_01", "eds_01"
    )

    updated = await get_conversation_by_id(db_session, conv.id)
    assert updated is not None
    # SQLite no almacena timezone, normalizamos ambas a UTC para comparar
    assert updated.updated_at > original_updated.replace(tzinfo=timezone.utc)


# -----------------------------------------------------------
# Tests de validación de schemas Pydantic
# -----------------------------------------------------------


def test_chat_request_validates_empty_message() -> None:
    """ChatRequest con message vacío debe lanzar ValidationError."""
    with pytest.raises(ValidationError):
        ChatRequest(message="", user_id="user_01", eds_id="eds_01")


def test_chat_request_validates_short_user_id() -> None:
    """ChatRequest con user_id vacío debe lanzar ValidationError."""
    with pytest.raises(ValidationError):
        ChatRequest(message="hola", user_id="", eds_id="eds_01")


def test_chat_request_validates_short_eds_id() -> None:
    """ChatRequest con eds_id vacío debe lanzar ValidationError."""
    with pytest.raises(ValidationError):
        ChatRequest(message="hola", user_id="user_01", eds_id="")


def test_chat_request_valid_payload() -> None:
    """ChatRequest con payload válido debe crear el objeto correctamente."""
    req = ChatRequest(
        message="¿Cuál es el procedimiento?",
        user_id="user_01",
        eds_id="eds_01",
    )
    assert req.message == "¿Cuál es el procedimiento?"
    assert req.user_id == "user_01"
    assert req.eds_id == "eds_01"
    assert req.conversation_id is None
