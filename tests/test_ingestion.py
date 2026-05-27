"""Tests para el servicio de ingesta de documentos (RAG)."""
from __future__ import annotations

# stdlib
import os
import tempfile
from pathlib import Path
from unittest.mock import AsyncMock, MagicMock, patch

# Configurar API key falsa para tests que tocan GeminiEmbeddingProvider
os.environ["GEMINI_API_KEY"] = "fake-test-key"


# terceros
import pytest
from fastapi.testclient import TestClient
from qdrant_client.models import PointStruct

# locales
from app.core.config import settings
from app.database.vector_store import VectorStore, VectorStoreError
from app.main import app
from app.services.document_parser import (
    chunk_text,
    extract_text_from_pdf,
    extract_text_from_docx,
    parse_and_chunk,
    scan_data_directory,
)
from app.services.embedding_service import EmbeddingProvider, get_embedding_provider
from app.services.ingestion_service import IngestionService, IngestionResult

client = TestClient(app)


# -----------------------------------------------------------
# Tests de scan_data_directory
# -----------------------------------------------------------


def test_scan_data_directory_creates_if_not_exists() -> None:
    """Si el directorio no existe, debe crearlo y retornar lista vacía."""
    with tempfile.TemporaryDirectory() as tmp:
        data_dir = Path(tmp) / "nonexistent"
        files = scan_data_directory(str(data_dir))
        assert files == []
        assert data_dir.exists()


def test_scan_data_directory_returns_pdf_and_docx() -> None:
    """Debe retornar solo archivos .pdf y .docx."""
    with tempfile.TemporaryDirectory() as tmp:
        data_dir = Path(tmp)
        (data_dir / "doc1.pdf").touch()
        (data_dir / "doc2.docx").touch()
        (data_dir / "not_a_doc.txt").touch()
        (data_dir / "image.png").touch()

        files = scan_data_directory(str(data_dir))
        assert len(files) == 2
        extensions = {f.suffix.lower() for f in files}
        assert extensions == {".pdf", ".docx"}


# -----------------------------------------------------------
# Tests de chunk_text
# -----------------------------------------------------------


def test_chunk_text_empty_returns_empty_list() -> None:
    """Texto vacío debe retornar lista vacía."""
    assert chunk_text("", chunk_size=100, overlap=20) == []


def test_chunk_text_single_chunk() -> None:
    """Texto más corto que chunk_size debe retornar un solo chunk."""
    text = "Hola mundo"
    chunks = chunk_text(text, chunk_size=100, overlap=20)
    assert len(chunks) == 1
    assert chunks[0] == text


def test_chunk_text_multiple_chunks() -> None:
    """Texto largo debe dividirse en múltiples chunks."""
    text = "A" * 500
    chunks = chunk_text(text, chunk_size=200, overlap=50)
    assert len(chunks) >= 2
    assert chunks[0] == "A" * 200
    # segundo chunk debe empezar con solapamiento
    assert len(chunks[1]) == 200


def test_chunk_text_with_overlap() -> None:
    """El solapamiento entre chunks debe ser correcto."""
    text = "ABCDEFGHIJ" * 10
    chunks = chunk_text(text, chunk_size=20, overlap=5)
    assert len(chunks) >= 6
    for i, chunk in enumerate(chunks):
        # el último chunk puede ser más corto
        if i < len(chunks) - 1:
            assert len(chunk) == 20, f"chunk {i} tiene largo {len(chunk)} esperado 20"
        else:
            assert len(chunk) <= 20


def test_chunk_text_overlap_not_greater_than_size() -> None:
    """Si overlap >= chunk_size debe lanzar ValueError."""
    with pytest.raises(ValueError):
        chunk_text("test", chunk_size=10, overlap=10)


# -----------------------------------------------------------
# Tests de extract_text_from_pdf (con PDF real creado en memoria)
# -----------------------------------------------------------


def test_extract_text_from_pdf_returns_text() -> None:
    """Debe extraer texto de un PDF válido."""
    with tempfile.TemporaryDirectory() as tmp:
        pdf_path = Path(tmp) / "test.pdf"
        _create_minimal_pdf(pdf_path, "Texto de prueba PDF")
        text = extract_text_from_pdf(pdf_path)
        assert "Texto de prueba PDF" in text


def test_extract_text_from_pdf_raises_on_invalid_file() -> None:
    """PDF inválido debe lanzar DocumentIngestionError."""
    from app.core.exceptions import DocumentIngestionError

    with tempfile.TemporaryDirectory() as tmp:
        pdf_path = Path(tmp) / "invalid.pdf"
        pdf_path.write_text("not a pdf", encoding="utf-8")
        with pytest.raises(DocumentIngestionError):
            extract_text_from_pdf(pdf_path)


# -----------------------------------------------------------
# Tests de parse_and_chunk
# -----------------------------------------------------------


def test_parse_and_chunk_return_dicts() -> None:
    """parse_and_chunk debe retornar lista de dicts con keys esperadas."""
    with tempfile.TemporaryDirectory() as tmp:
        pdf_path = Path(tmp) / "test.pdf"
        text_content = "Hello World! " * 100
        _create_minimal_pdf(pdf_path, text_content)

        chunks = parse_and_chunk(pdf_path, chunk_size=200, overlap=30)
        assert len(chunks) >= 1
        for c in chunks:
            assert "text" in c
            assert "source_file" in c
            assert "chunk_index" in c
            assert c["source_file"] == "test.pdf"


# -----------------------------------------------------------
# Tests de VectorStore (mockeando QdrantClient)
# -----------------------------------------------------------


def test_vector_store_ensure_collection_creates() -> None:
    """ensure_collection debe crear colección si no existe."""
    store = VectorStore("test_collection")
    mock_client = MagicMock()
    mock_client.get_collections.return_value.collections = []
    store._client = mock_client

    store.ensure_collection(vector_size=128)

    mock_client.create_collection.assert_called_once()
    _, kwargs = mock_client.create_collection.call_args
    assert kwargs["vectors_config"].size == 128


def test_vector_store_upsert_points() -> None:
    """upsert_points debe llamar a QdrantClient.upsert."""
    store = VectorStore("test_collection")
    mock_client = MagicMock()
    store._client = mock_client

    points = [PointStruct(id=1, vector=[0.1] * 128, payload={"text": "test"})]
    result = store.upsert_points(points)
    assert result == 1
    mock_client.upsert.assert_called_once()


def test_vector_store_upsert_empty_returns_zero() -> None:
    """upsert_points con lista vacía debe retornar 0 sin llamar a la API."""
    store = VectorStore("test_collection")
    mock_client = MagicMock()
    store._client = mock_client

    result = store.upsert_points([])
    assert result == 0
    mock_client.upsert.assert_not_called()


# -----------------------------------------------------------
# Tests de EmbeddingService (mockeado)
# -----------------------------------------------------------


class MockEmbeddingProvider(EmbeddingProvider):
    """Proveedor mock para testing."""

    async def generate_embedding(self, text: str) -> list[float]:
        return [0.1] * 128

    def embedding_dimension(self) -> int:
        return 128


def test_get_embedding_provider_returns_gemini_by_default() -> None:
    """Por defecto debe retornar GeminiEmbeddingProvider."""
    original = settings.use_ollama
    settings.use_ollama = False
    try:
        provider = get_embedding_provider()
        from app.services.embedding_service import GeminiEmbeddingProvider
        assert isinstance(provider, GeminiEmbeddingProvider)
    finally:
        settings.use_ollama = original


def test_get_embedding_provider_returns_ollama_when_configured() -> None:
    """Con USE_OLLAMA=True debe retornar OllamaEmbeddingProvider."""
    original = settings.use_ollama
    settings.use_ollama = True
    try:
        provider = get_embedding_provider()
        from app.services.embedding_service import OllamaEmbeddingProvider
        assert isinstance(provider, OllamaEmbeddingProvider)
    finally:
        settings.use_ollama = original


# -----------------------------------------------------------
# Tests de IngestionService (con mocks)
# -----------------------------------------------------------


@pytest.mark.asyncio
async def test_ingestion_service_no_files() -> None:
    """Con directorio vacío, el resultado debe tener total_files=0."""
    with tempfile.TemporaryDirectory() as tmp:
        settings.data_dir = tmp
        mock_embedding = MockEmbeddingProvider()
        mock_vector = MagicMock(spec=VectorStore)

        service = IngestionService(
            vector_store=mock_vector,
            embedding_provider=mock_embedding,
        )
        result = await service.run_ingest(tmp)
        assert result.total_files == 0
        assert result.total_chunks == 0
        assert result.total_inserted == 0


@pytest.mark.asyncio
async def test_ingestion_service_processes_files() -> None:
    """Con un archivo PDF, debe generar chunks e insertarlos."""
    with tempfile.TemporaryDirectory() as tmp:
        pdf_path = Path(tmp) / "test.pdf"
        _create_minimal_pdf(pdf_path, ("Hello World! " * 500))

        mock_embedding = MockEmbeddingProvider()
        mock_vector = MagicMock(spec=VectorStore)
        mock_vector.upsert_points.return_value = 5

        service = IngestionService(
            vector_store=mock_vector,
            embedding_provider=mock_embedding,
        )
        result = await service.run_ingest(tmp)

        assert result.total_files == 1
        assert result.total_chunks > 0
        assert result.total_inserted > 0
        assert "test.pdf" in result.processed_files
        assert result.errors == []


@pytest.mark.asyncio
async def test_ingestion_service_handles_error_gracefully() -> None:
    """Si un archivo falla, debe registrar el error y continuar."""
    with tempfile.TemporaryDirectory() as tmp:
        bad_pdf = Path(tmp) / "bad.pdf"
        bad_pdf.write_text("not a pdf", encoding="utf-8")

        good_pdf = Path(tmp) / "good.pdf"
        _create_minimal_pdf(good_pdf, "Good content")

        mock_embedding = MockEmbeddingProvider()
        mock_vector = MagicMock(spec=VectorStore)
        mock_vector.upsert_points.return_value = 2

        service = IngestionService(
            vector_store=mock_vector,
            embedding_provider=mock_embedding,
        )
        result = await service.run_ingest(tmp)

        assert len(result.errors) == 1
        assert "bad.pdf" in result.errors[0]
        assert "good.pdf" in result.processed_files


# -----------------------------------------------------------
# Tests de integración de API (FastAPI TestClient)
# -----------------------------------------------------------


def test_health_endpoint() -> None:
    """GET /health debe retornar status ok."""
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_ingest_status_returns_no_data_initially() -> None:
    """GET /ingest/status sin ingesta previa debe indicar no_data."""
    import app.api.ingestion as ingestion_api
    ingestion_api._last_result = None
    response = client.get("/ingest/status")
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "no_data"


def test_trigger_ingest_returns_202() -> None:
    """POST /ingest/trigger debe retornar 202 Accepted."""
    response = client.post("/ingest/trigger")
    assert response.status_code == 202
    data = response.json()
    assert data["status"] == "accepted"


# -----------------------------------------------------------
# Helpers
# -----------------------------------------------------------


def _create_minimal_pdf(path: Path, text: str) -> None:
    """Crea un PDF mínimo con texto para testing."""
    from io import BytesIO
    from reportlab.pdfgen import canvas
    buf = BytesIO()
    c = canvas.Canvas(buf)
    c.drawString(10, 800, text[:200])
    c.save()
    path.write_bytes(buf.getvalue())
