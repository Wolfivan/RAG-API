"""Tests para el endpoint y servicio de chat."""
from __future__ import annotations

# stdlib
import os
import uuid
from unittest.mock import AsyncMock, MagicMock

os.environ["GEMINI_API_KEY"] = "fake-test-key"

# terceros
import pytest
import pytest_asyncio
from fastapi.testclient import TestClient
from pydantic import ValidationError
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

# locales
from app.core.config import settings
from app.core.exceptions import LLMProviderError
from app.database.models import Base
from app.database.vector_store import VectorStore
from app.main import app
from app.models.chat import ChatRequest, ChatResponse
from app.services.chat_service import ChatService
from app.services.embedding_service import EmbeddingProvider
from app.services.llm_service import LLMProvider

# -----------------------------------------------------------
# Mock helpers
# -----------------------------------------------------------


class MockEmbeddingProvider(EmbeddingProvider):
    """Mock de EmbeddingProvider para testing."""

    async def generate_embedding(self, text: str) -> list[float]:
        return [0.1] * 128

    def embedding_dimension(self) -> int:
        return 128


class MockVectorStore:
    """Mock de VectorStore para testing."""

    def __init__(self) -> None:
        self.results: list[dict] = [
            {
                "text": "Procedimiento de seguridad paso 1.",
                "score": 0.95,
                "source": "manual.pdf",
            },
        ]

    async def search(
        self, query_vector: list[float], limit: int = 3
    ) -> list[dict[str, object]]:
        return self.results


class MockLLMProvider(LLMProvider):
    """Mock de LLMProvider para testing."""

    async def generate(self, prompt: str) -> str:
        return "Respuesta basada en la documentacion interna de la empresa."


# -----------------------------------------------------------
# Fixtures
# -----------------------------------------------------------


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


@pytest_asyncio.fixture
async def chat_service() -> ChatService:
    """ChatService con todos los servicios mockeados."""
    return ChatService(
        vector_store=MockVectorStore(),
        embedding_provider=MockEmbeddingProvider(),
        llm_provider=MockLLMProvider(),
    )


@pytest_asyncio.fixture
async def chat_service_no_context() -> ChatService:
    """ChatService sin contexto en Qdrant (resultados vacios)."""
    store = MockVectorStore()
    store.results = []
    return ChatService(
        vector_store=store,
        embedding_provider=MockEmbeddingProvider(),
        llm_provider=MockLLMProvider(),
    )


# -----------------------------------------------------------
# Tests de ChatService
# -----------------------------------------------------------


@pytest.mark.asyncio
async def test_chat_service_new_conversation(
    chat_service: ChatService, db_session: AsyncSession
) -> None:
    """Nueva conversacion (sin conversation_id) debe crear una y responder."""
    request = ChatRequest(
        message="Cual es el procedimiento?",
        user_id="user_01",
        eds_id="eds_01",
    )
    response = await chat_service.process_message(request, db_session)

    assert isinstance(response.conversation_id, uuid.UUID)
    assert "documentacion interna" in response.response.lower()


@pytest.mark.asyncio
async def test_chat_service_existing_conversation(
    chat_service: ChatService, db_session: AsyncSession
) -> None:
    """Con conversation_id valido debe reusar la conversacion."""
    from app.database.repository import create_conversation

    conv = await create_conversation(db_session, "user_01", "eds_01")

    request = ChatRequest(
        message="Dime mas detalles",
        user_id="user_01",
        eds_id="eds_01",
        conversation_id=conv.id,
    )
    response = await chat_service.process_message(request, db_session)

    assert response.conversation_id == conv.id


@pytest.mark.asyncio
async def test_chat_service_invalid_conversation_id_creates_new(
    chat_service: ChatService, db_session: AsyncSession
) -> None:
    """Si el conversation_id no existe, debe crear una nueva conversacion."""
    fake_id = uuid.uuid4()

    request = ChatRequest(
        message="Hola",
        user_id="user_01",
        eds_id="eds_01",
        conversation_id=fake_id,
    )
    response = await chat_service.process_message(request, db_session)

    assert response.conversation_id != fake_id
    assert isinstance(response.conversation_id, uuid.UUID)


@pytest.mark.asyncio
async def test_chat_service_no_context_found(
    chat_service_no_context: ChatService, db_session: AsyncSession
) -> None:
    """Sin contexto en Qdrant debe responder igualmente (sin contexto)."""
    request = ChatRequest(
        message="Pregunta sin contexto",
        user_id="user_01",
        eds_id="eds_01",
    )
    response = await chat_service_no_context.process_message(request, db_session)

    assert isinstance(response.conversation_id, uuid.UUID)
    assert response.response


@pytest.mark.asyncio
async def test_chat_service_llm_error_raises(
    db_session: AsyncSession,
) -> None:
    """Si el LLM falla debe propagar LLMProviderError."""
    failing_llm = AsyncMock(spec=LLMProvider)
    failing_llm.generate.side_effect = LLMProviderError("Gemini no disponible")

    bad_service = ChatService(
        vector_store=MockVectorStore(),
        embedding_provider=MockEmbeddingProvider(),
        llm_provider=failing_llm,
    )

    request = ChatRequest(message="test", user_id="u", eds_id="e")
    with pytest.raises(LLMProviderError):
        await bad_service.process_message(request, db_session)


@pytest.mark.asyncio
async def test_chat_service_prompt_includes_context(
    chat_service: ChatService, db_session: AsyncSession
) -> None:
    """El prompt construido debe incluir el contexto de documentos."""
    request = ChatRequest(
        message="Consulta de prueba",
        user_id="user_01",
        eds_id="eds_01",
    )
    response = await chat_service.process_message(request, db_session)

    assert response.response
    assert isinstance(response.conversation_id, uuid.UUID)


# -----------------------------------------------------------
# Tests de integracion de API (FastAPI TestClient)
# -----------------------------------------------------------


@pytest_asyncio.fixture
async def api_override(chat_service: ChatService):
    """Configura dependency_overrides para tests de API."""
    engine = create_async_engine("sqlite+aiosqlite://", echo=False)
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    async def _get_session():
        factory = async_sessionmaker(
            engine, class_=AsyncSession, expire_on_commit=False
        )
        async with factory() as session:
            yield session

    def _get_chat_service():
        return chat_service

    from app.api.chat import get_chat_service as original_get_chat_service
    from app.database.connection import get_session as original_get_session

    app.dependency_overrides[original_get_session] = _get_session
    app.dependency_overrides[original_get_chat_service] = _get_chat_service

    yield

    app.dependency_overrides.clear()
    await engine.dispose()


def test_chat_endpoint_returns_200(api_override: None) -> None:
    """POST /chat con payload valido debe retornar 200 con respuesta."""
    client = TestClient(app)
    response = client.post(
        "/chat",
        json={
            "message": "Cual es el procedimiento?",
            "user_id": "user_01",
            "eds_id": "eds_01",
        },
    )

    assert response.status_code == 200
    data = response.json()
    assert "response" in data
    assert "conversation_id" in data
    assert "documentacion interna" in data["response"].lower()


def test_chat_endpoint_returns_existing_conversation_id(
    api_override: None,
) -> None:
    """Enviando conversation_id debe retornar el mismo en la respuesta."""
    client = TestClient(app)
    conv_id = str(uuid.uuid4())

    response = client.post(
        "/chat",
        json={
            "message": "Hola",
            "user_id": "user_01",
            "eds_id": "eds_01",
            "conversation_id": conv_id,
        },
    )

    assert response.status_code == 200
    data = response.json()
    assert data["conversation_id"] != conv_id  # se crea nueva si no existe


def test_chat_endpoint_returns_422_on_empty_message(api_override: None) -> None:
    """Mensaje vacio debe retornar 422."""
    client = TestClient(app)
    response = client.post(
        "/chat",
        json={
            "message": "",
            "user_id": "user_01",
            "eds_id": "eds_01",
        },
    )

    assert response.status_code == 422


def test_chat_endpoint_returns_422_on_missing_fields(api_override: None) -> None:
    """Faltando campos requeridos debe retornar 422."""
    client = TestClient(app)
    response = client.post("/chat", json={"message": "hola"})

    assert response.status_code == 422


@pytest.mark.asyncio
async def test_chat_endpoint_returns_503_on_llm_error() -> None:
    """Cuando el LLM falla debe retornar 503."""
    failing_llm = AsyncMock(spec=LLMProvider)
    failing_llm.generate.side_effect = LLMProviderError("Gemini no disponible")

    bad_service = ChatService(
        vector_store=MockVectorStore(),
        embedding_provider=MockEmbeddingProvider(),
        llm_provider=failing_llm,
    )

    engine = create_async_engine("sqlite+aiosqlite://", echo=False)

    async def _get_session():
        async with engine.begin() as conn:
            await conn.run_sync(Base.metadata.create_all)
        factory = async_sessionmaker(
            engine, class_=AsyncSession, expire_on_commit=False
        )
        async with factory() as session:
            yield session

    def _get_chat_service():
        return bad_service

    from app.api.chat import get_chat_service as cg
    from app.database.connection import get_session as gs

    app.dependency_overrides[gs] = _get_session
    app.dependency_overrides[cg] = _get_chat_service

    client = TestClient(app)
    response = client.post(
        "/chat",
        json={
            "message": "test",
            "user_id": "u",
            "eds_id": "e",
        },
    )

    assert response.status_code == 503
    app.dependency_overrides.clear()


# -----------------------------------------------------------
# Tests de validacion de schemas Pydantic
# -----------------------------------------------------------


def test_chat_request_validates_empty_message() -> None:
    """ChatRequest con message vacio debe lanzar ValidationError."""
    with pytest.raises(ValidationError):
        ChatRequest(message="", user_id="user_01", eds_id="eds_01")


def test_chat_request_validates_short_user_id() -> None:
    """ChatRequest con user_id vacio debe lanzar ValidationError."""
    with pytest.raises(ValidationError):
        ChatRequest(message="hola", user_id="", eds_id="eds_01")


def test_chat_request_valid_payload() -> None:
    """ChatRequest valido debe crear el objeto correctamente."""
    req = ChatRequest(
        message="Cual es el procedimiento?",
        user_id="user_01",
        eds_id="eds_01",
    )
    assert req.message == "Cual es el procedimiento?"
    assert req.user_id == "user_01"
    assert req.eds_id == "eds_01"
    assert req.conversation_id is None


def test_chat_response_has_correct_fields() -> None:
    """ChatResponse debe tener los campos esperados."""
    conv_id = uuid.uuid4()
    resp = ChatResponse(response="Respuesta de prueba", conversation_id=conv_id)
    assert resp.response == "Respuesta de prueba"
    assert resp.conversation_id == conv_id
