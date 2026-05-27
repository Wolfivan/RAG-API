"""Tests para el servicio de orquestación de LLM."""
from __future__ import annotations

# stdlib
import os
from unittest.mock import AsyncMock, MagicMock, patch

# terceros
import pytest

# locales
from app.core.config import settings
from app.core.exceptions import LLMProviderError
from app.services.llm_service import (
    GeminiLLMProvider,
    LLMProvider,
    OllamaLLMProvider,
    get_llm_provider,
)

os.environ["GEMINI_API_KEY"] = "fake-test-key"


# -----------------------------------------------------------
# Tests de factory
# -----------------------------------------------------------


def test_get_llm_provider_returns_gemini_by_default() -> None:
    """Por defecto debe retornar GeminiLLMProvider."""
    original = settings.use_ollama
    settings.use_ollama = False
    try:
        provider = get_llm_provider()
        assert isinstance(provider, GeminiLLMProvider)
    finally:
        settings.use_ollama = original


def test_get_llm_provider_returns_ollama_when_configured() -> None:
    """Con USE_OLLAMA=True debe retornar OllamaLLMProvider."""
    original = settings.use_ollama
    settings.use_ollama = True
    try:
        provider = get_llm_provider()
        assert isinstance(provider, OllamaLLMProvider)
    finally:
        settings.use_ollama = original


# -----------------------------------------------------------
# Tests de GeminiLLMProvider
# -----------------------------------------------------------


def test_gemini_provider_raises_without_api_key() -> None:
    """Sin API key debe lanzar LLMProviderError."""
    with patch.object(settings, "gemini_api_key", ""):
        with pytest.raises(LLMProviderError, match="GEMINI_API_KEY"):
            GeminiLLMProvider()


@pytest.mark.asyncio
async def test_gemini_provider_generate_returns_text() -> None:
    """generate debe retornar el texto de respuesta del modelo sin systemInstruction ni generationConfig."""
    mock_response = MagicMock()
    mock_response.json.return_value = {
        "candidates": [{"content": {"parts": [{"text": "Respuesta de prueba"}]}}]
    }
    mock_response.raise_for_status.return_value = None

    mock_client = AsyncMock()
    mock_client.post.return_value = mock_response
    mock_client.__aenter__ = AsyncMock(return_value=mock_client)
    mock_client.__aexit__ = AsyncMock(return_value=None)

    with patch("httpx.AsyncClient", return_value=mock_client):
        provider = GeminiLLMProvider()
        result = await provider.generate("¿Qué dice la norma?")
        assert result == "Respuesta de prueba"
        mock_client.post.assert_called_once()
        _, kwargs = mock_client.post.call_args
        payload = kwargs["json"]
        assert "contents" in payload
        assert "systemInstruction" not in payload, "No debe enviar systemInstruction (ya va en contents)"
        assert "generationConfig" not in payload, "No debe enviar generationConfig"


@pytest.mark.asyncio
async def test_gemini_provider_generate_raises_on_http_400() -> None:
    """HTTP 400 del API debe incluir el body del error en LLMProviderError."""
    import httpx
    mock_response = MagicMock(spec=httpx.Response)
    mock_response.status_code = 400
    mock_response.text = '{"error":{"message":"Developer instruction is not enabled","status":"INVALID_ARGUMENT"}}'
    mock_response.raise_for_status.side_effect = httpx.HTTPStatusError(
        "400 Bad Request", request=MagicMock(), response=mock_response
    )

    mock_client = AsyncMock()
    mock_client.post.return_value = mock_response
    mock_client.__aenter__ = AsyncMock(return_value=mock_client)
    mock_client.__aexit__ = AsyncMock(return_value=None)

    with patch("httpx.AsyncClient", return_value=mock_client):
        provider = GeminiLLMProvider()
        with pytest.raises(LLMProviderError) as exc_info:
            await provider.generate("test")
        assert "400" in str(exc_info.value)
        assert "Developer instruction" in str(exc_info.value)


@pytest.mark.asyncio
async def test_gemini_provider_generate_raises_on_empty_response() -> None:
    """Respuesta vacía del modelo debe lanzar LLMProviderError."""
    mock_response = MagicMock()
    mock_response.json.return_value = {
        "candidates": [{"content": {"parts": [{"text": ""}]}}]
    }
    mock_response.raise_for_status.return_value = None

    mock_client = AsyncMock()
    mock_client.post.return_value = mock_response
    mock_client.__aenter__ = AsyncMock(return_value=mock_client)
    mock_client.__aexit__ = AsyncMock(return_value=None)

    with patch("httpx.AsyncClient", return_value=mock_client):
        provider = GeminiLLMProvider()
        with pytest.raises(LLMProviderError, match="respuesta vacía"):
            await provider.generate("test")


# -----------------------------------------------------------
# Tests de OllamaLLMProvider
# -----------------------------------------------------------


@pytest.mark.asyncio
async def test_ollama_provider_generate_returns_text() -> None:
    """generate debe retornar el texto de respuesta de Ollama."""
    provider = OllamaLLMProvider()
    mock_response = MagicMock()
    mock_response.json.return_value = {"response": "Respuesta Ollama"}
    mock_response.raise_for_status.return_value = None
    mock_response.__aenter__ = AsyncMock(return_value=mock_response)
    mock_response.__aexit__ = AsyncMock(return_value=None)

    mock_client = AsyncMock()
    mock_client.post.return_value = mock_response
    mock_client.__aenter__ = AsyncMock(return_value=mock_client)
    mock_client.__aexit__ = AsyncMock(return_value=None)

    with patch("httpx.AsyncClient", return_value=mock_client):
        result = await provider.generate("¿Qué dice la norma?")
        assert result == "Respuesta Ollama"
        mock_client.post.assert_called_once()
        _, kwargs = mock_client.post.call_args
        assert kwargs["json"]["model"] == settings.ollama_model
        assert kwargs["json"]["stream"] is False


@pytest.mark.asyncio
async def test_ollama_provider_generate_connection_error() -> None:
    """Error de conexión debe lanzar LLMProviderError."""
    provider = OllamaLLMProvider()
    mock_client = AsyncMock()
    mock_client.post.side_effect = ConnectionError("No reachable")
    mock_client.__aenter__ = AsyncMock(return_value=mock_client)
    mock_client.__aexit__ = AsyncMock(return_value=None)

    with patch("httpx.AsyncClient", return_value=mock_client):
        with pytest.raises(LLMProviderError, match="No reachable"):
            await provider.generate("test")


# -----------------------------------------------------------
# Tests de retry
# -----------------------------------------------------------


@pytest.mark.asyncio
async def test_retry_succeeds_on_second_attempt() -> None:
    """Debe reintentar y tener éxito en el segundo intento."""
    calls = []

    async def flaky_func(prompt: str) -> str:
        calls.append(prompt)
        if len(calls) < 2:
            raise ConnectionError("Temporary failure")
        return "success"

    original = settings.max_retries
    settings.max_retries = 3
    try:
        from app.services.llm_service import _async_with_retry
        result = await _async_with_retry(flaky_func, "test")
        assert result == "success"
        assert len(calls) == 2
    finally:
        settings.max_retries = original


@pytest.mark.asyncio
async def test_retry_exhausts_all_attempts() -> None:
    """Cuando todos los intentos fallan debe lanzar LLMProviderError."""
    async def always_fails(prompt: str) -> str:
        raise ConnectionError("Always fails")

    original = settings.max_retries
    settings.max_retries = 2
    try:
        from app.services.llm_service import _async_with_retry
        with pytest.raises(LLMProviderError, match="Fallaron todos"):
            await _async_with_retry(always_fails, "test")
    finally:
        settings.max_retries = original


# -----------------------------------------------------------
# Tests de streaming (Ollama)
# -----------------------------------------------------------


def test_ollama_stream_method_signature() -> None:
    """generate_stream debe ser un método async que produce strings."""
    provider = OllamaLLMProvider()
    stream = provider.generate_stream("test")
    # Verifica que retorna un AsyncIterator
    assert hasattr(stream, "__aiter__"), "generate_stream debe retornar un AsyncIterator"
    assert hasattr(stream, "__anext__"), "generate_stream debe retornar un AsyncIterator"


@pytest.mark.asyncio
async def test_gemini_stream_raises_on_empty_api_key() -> None:
    """generate_stream sin API key debe lanzar LLMProviderError."""
    original = settings.gemini_api_key
    settings.gemini_api_key = ""
    try:
        with pytest.raises(LLMProviderError, match="GEMINI_API_KEY"):
            provider = GeminiLLMProvider()
            async for _ in provider.generate_stream("test"):
                pass
    finally:
        settings.gemini_api_key = original


# -----------------------------------------------------------
# Tests de integración de API (health check que ya existe)
# -----------------------------------------------------------


def test_llm_provider_is_abstract() -> None:
    """LLMProvider no debe ser instanciable directamente."""
    with pytest.raises(TypeError):
        LLMProvider()  # type: ignore[abstract]
