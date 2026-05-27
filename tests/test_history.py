"""Tests para endpoints de consulta de historial."""
from __future__ import annotations

# stdlib
import uuid
from datetime import datetime, timedelta, timezone

# terceros
import pytest
import pytest_asyncio
from fastapi.testclient import TestClient
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

# locales
from app.core.exceptions import ConversationNotFoundError, DatabaseError
from app.database.models import Base
from app.database.repository import (
    create_conversation,
    list_conversations_by_user,
    save_message,
)
from app.main import app
from app.models.chat import SessionSummary, SessionsResponse

# -----------------------------------------------------------
# Fixtures
# -----------------------------------------------------------


@pytest_asyncio.fixture
async def db_session() -> AsyncSession:
    engine = create_async_engine("sqlite+aiosqlite://", echo=False)
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    factory = async_sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)
    async with factory() as session:
        yield session
    await engine.dispose()


@pytest_asyncio.fixture
async def seeded_db(db_session: AsyncSession) -> AsyncSession:
    """Crea datos de prueba: 2 conversaciones para user_01, 1 para user_02."""
    conv1 = await create_conversation(db_session, "user_01", "eds_001")
    conv2 = await create_conversation(db_session, "user_01", "eds_002")
    await create_conversation(db_session, "user_02", "eds_001")

    await save_message(db_session, conv1.id, "user", "Hola", "user_01", "eds_001")
    await save_message(db_session, conv1.id, "assistant", "Hola, en que puedo ayudar?", "user_01", "eds_001")
    await save_message(db_session, conv2.id, "user", "Consulta EDS 2", "user_01", "eds_002")
    return db_session


@pytest_asyncio.fixture
async def api_override(seeded_db: AsyncSession):
    async def _get_session():
        yield seeded_db
    from app.database.connection import get_session as gs
    app.dependency_overrides[gs] = _get_session
    yield
    app.dependency_overrides.clear()


# -----------------------------------------------------------
# Tests de repository: filtros
# -----------------------------------------------------------


@pytest.mark.asyncio
async def test_list_by_user_returns_all(seeded_db: AsyncSession) -> None:
    convs = await list_conversations_by_user(seeded_db, "user_01")
    assert len(convs) == 2


@pytest.mark.asyncio
async def test_list_by_user_filters_eds(seeded_db: AsyncSession) -> None:
    convs = await list_conversations_by_user(seeded_db, "user_01", eds_id="eds_001")
    assert len(convs) == 1
    assert convs[0].eds_id == "eds_001"


@pytest.mark.asyncio
async def test_list_by_user_filters_date_range(seeded_db: AsyncSession) -> None:
    yesterday = datetime.now(timezone.utc) - timedelta(days=1)
    tomorrow = datetime.now(timezone.utc) + timedelta(days=1)
    convs = await list_conversations_by_user(
        seeded_db, "user_01", start_date=yesterday, end_date=tomorrow
    )
    assert len(convs) == 2


@pytest.mark.asyncio
async def test_list_by_user_no_results(seeded_db: AsyncSession) -> None:
    convs = await list_conversations_by_user(seeded_db, "user_03")
    assert convs == []


@pytest.mark.asyncio
async def test_list_by_user_combined_filters(seeded_db: AsyncSession) -> None:
    convs = await list_conversations_by_user(
        seeded_db, "user_01", eds_id="eds_002"
    )
    assert len(convs) == 1


# -----------------------------------------------------------
# Tests de API: GET /history/{conversation_id}
# -----------------------------------------------------------


def test_get_history_returns_messages(api_override: None) -> None:
    client = TestClient(app)
    resp = client.get("/sessions/user_01")
    assert resp.status_code == 200
    sessions = resp.json()["sessions"]
    assert len(sessions) > 0
    conv_id = sessions[0]["id"]

    resp = client.get(f"/history/{conv_id}?user_id=user_01&limit=10")
    assert resp.status_code == 200
    data = resp.json()
    assert data["conversation_id"] == conv_id
    assert len(data["messages"]) > 0


def test_get_history_404_on_not_found(api_override: None) -> None:
    client = TestClient(app)
    resp = client.get(f"/history/{uuid.uuid4()}?user_id=user_01")
    assert resp.status_code == 404


def test_get_history_403_on_wrong_user(api_override: None) -> None:
    client = TestClient(app)
    resp = client.get("/sessions/user_01")
    conv_id = resp.json()["sessions"][0]["id"]

    resp = client.get(f"/history/{conv_id}?user_id=user_02")
    assert resp.status_code == 403


# -----------------------------------------------------------
# Tests de API: GET /sessions/{user_id}
# -----------------------------------------------------------


def test_get_sessions_returns_list(api_override: None) -> None:
    client = TestClient(app)
    resp = client.get("/sessions/user_01")
    assert resp.status_code == 200
    data = resp.json()
    assert "sessions" in data


def test_get_sessions_empty_for_unknown_user(api_override: None) -> None:
    client = TestClient(app)
    resp = client.get("/sessions/user_unknown")
    assert resp.status_code == 200
    assert resp.json()["sessions"] == []


def test_get_sessions_filters_by_eds(api_override: None) -> None:
    client = TestClient(app)
    resp = client.get("/sessions/user_01?eds_id=eds_001")
    assert resp.status_code == 200
    sessions = resp.json()["sessions"]
    for s in sessions:
        assert s["eds_id"] == "eds_001"


# -----------------------------------------------------------
# Tests de schemas Pydantic
# -----------------------------------------------------------


def test_session_summary_schema() -> None:
    now = datetime.now(timezone.utc)
    s = SessionSummary(id=uuid.uuid4(), user_id="u1", eds_id="e1", created_at=now, updated_at=now)
    assert s.user_id == "u1"


def test_sessions_response_schema() -> None:
    now = datetime.now(timezone.utc)
    s = SessionSummary(id=uuid.uuid4(), user_id="u1", eds_id="e1", created_at=now, updated_at=now)
    resp = SessionsResponse(sessions=[s])
    assert len(resp.sessions) == 1
