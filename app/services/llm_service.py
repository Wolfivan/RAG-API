"""Abstracción del proveedor de LLM para generación de respuestas."""
from __future__ import annotations

# stdlib
import asyncio
import logging
from abc import ABC, abstractmethod
from collections.abc import AsyncIterator
from typing import Any

# locales
from app.core.config import settings
from app.core.exceptions import LLMProviderError

logger = logging.getLogger(__name__)


class LLMProvider(ABC):
    """Interfaz para generación de respuestas vía LLM."""

    @abstractmethod
    async def generate(self, prompt: str) -> str:
        """Genera una respuesta completa para el prompt dado."""

    async def generate_stream(self, prompt: str) -> AsyncIterator[str]:
        """Genera respuesta en streaming (opcional)."""
        yield await self.generate(prompt)


class GeminiLLMProvider(LLMProvider):
    """Genera respuestas usando REST directo a la API v1 de Google Gemini."""

    def __init__(self) -> None:
        if not settings.gemini_api_key:
            raise LLMProviderError("GEMINI_API_KEY no configurada")
        self._model = settings.llm_model
        self._temperature = settings.llm_temperature
        self._system_prompt = settings.system_prompt

    async def generate(self, prompt: str) -> str:
        return await _async_with_retry(self._do_generate, prompt)

    async def _do_generate(self, prompt: str) -> str:
        import httpx
        try:
            url = f"https://generativelanguage.googleapis.com/v1/models/{self._model}:generateContent"
            headers = {"Content-Type": "application/json"}
            payload = {
                "contents": [{"parts": [{"text": prompt}]}],
            }
            async with httpx.AsyncClient(timeout=60) as client:
                response = await client.post(
                    url,
                    headers=headers,
                    params={"key": settings.gemini_api_key},
                    json=payload,
                )
                response.raise_for_status()
                data = response.json()
            candidates = data.get("candidates", [])
            if not candidates:
                raise LLMProviderError("El modelo retornó una respuesta vacía")
            text = candidates[0].get("content", {}).get("parts", [{}])[0].get("text", "")
            if not text:
                raise LLMProviderError("El modelo retornó una respuesta vacía")
            return text
        except httpx.HTTPStatusError as exc:
            logger.error("Gemini API respondio con HTTP %s: %s", exc.response.status_code, exc.response.text)
            raise LLMProviderError(f"Gemini API error {exc.response.status_code}: {exc.response.text}") from exc
        except LLMProviderError:
            raise
        except Exception as exc:
            raise LLMProviderError(f"Error en Gemini: {exc}") from exc

    async def generate_stream(self, prompt: str) -> AsyncIterator[str]:
        import httpx
        url = f"https://generativelanguage.googleapis.com/v1/models/{self._model}:streamGenerateContent?alt=sse"
        headers = {"Content-Type": "application/json"}
        payload = {
            "contents": [{"parts": [{"text": prompt}]}],
        }
        try:
            async with httpx.AsyncClient(timeout=120) as client:
                async with client.stream(
                    "POST", url, headers=headers, params={"key": settings.gemini_api_key}, json=payload
                ) as response:
                    response.raise_for_status()
                    async for line in response.aiter_lines():
                        if line.startswith("data: "):
                            import json
                            chunk = json.loads(line[6:])
                            for candidate in chunk.get("candidates", []):
                                for part in candidate.get("content", {}).get("parts", []):
                                    text = part.get("text", "")
                                    if text:
                                        yield text
        except httpx.HTTPStatusError as exc:
            logger.error("Gemini API streaming respondio con HTTP %s: %s", exc.response.status_code, exc.response.text)
            raise LLMProviderError(f"Gemini API error {exc.response.status_code}: {exc.response.text}") from exc
        except Exception as exc:
            raise LLMProviderError(f"Error en Gemini streaming: {exc}") from exc


class OllamaLLMProvider(LLMProvider):
    """Genera respuestas usando Ollama local."""

    def __init__(self) -> None:
        self._model = settings.ollama_model
        self._temperature = settings.llm_temperature
        self._system_prompt = settings.system_prompt
        self._base_url = "http://localhost:11434"

    async def generate(self, prompt: str) -> str:
        return await _async_with_retry(self._do_generate, prompt)

    async def _do_generate(self, prompt: str) -> str:
        import httpx

        try:
            payload = {
                "model": self._model,
                "prompt": prompt,
                "system": self._system_prompt,
                "stream": False,
                "options": {"temperature": self._temperature},
            }
            async with httpx.AsyncClient(timeout=60) as client:
                response = await client.post(
                    f"{self._base_url}/api/generate",
                    json=payload,
                )
                response.raise_for_status()
                data = response.json()
                if "response" not in data:
                    raise LLMProviderError("Ollama retornó una respuesta vacía")
                return data["response"]
        except httpx.ConnectError as exc:
            raise LLMProviderError(
                f"No se pudo conectar con Ollama en {self._base_url}: {exc}"
            ) from exc
        except httpx.TimeoutException as exc:
            raise LLMProviderError(f"Timeout al conectar con Ollama: {exc}") from exc
        except httpx.HTTPStatusError as exc:
            raise LLMProviderError(f"Error HTTP en Ollama: {exc}") from exc
        except LLMProviderError:
            raise
        except Exception as exc:
            raise LLMProviderError(f"Error en Ollama: {exc}") from exc

    async def generate_stream(self, prompt: str) -> AsyncIterator[str]:
        import httpx

        async with httpx.AsyncClient(timeout=60) as client:
            payload = {
                "model": self._model,
                "prompt": prompt,
                "system": self._system_prompt,
                "stream": True,
                "options": {"temperature": self._temperature},
            }
            try:
                async with client.stream(
                    "POST", f"{self._base_url}/api/generate", json=payload
                ) as response:
                    response.raise_for_status()
                    async for line in response.aiter_lines():
                        if not line.strip():
                            continue
                        import json
                        data = json.loads(line)
                        chunk = data.get("response", "")
                        if chunk:
                            yield chunk
            except Exception as exc:
                raise LLMProviderError(f"Error en Ollama streaming: {exc}") from exc


def get_llm_provider() -> LLMProvider:
    """Factory: retorna el proveedor de LLM según configuración."""
    if settings.use_ollama:
        logger.info("Usando proveedor de LLM local (Ollama)")
        return OllamaLLMProvider()
    logger.info("Usando proveedor de LLM Gemini")
    return GeminiLLMProvider()


async def _async_with_retry(func: Any, prompt: str) -> str:
    """Ejecuta func(prompt) con reintentos exponenciales asincrónicos."""
    max_retries = settings.max_retries
    last_exception: Exception | None = None

    for attempt in range(1, max_retries + 1):
        try:
            return await func(prompt)
        except (
            ConnectionError,
            TimeoutError,
        ) as exc:
            last_exception = exc
            logger.warning(
                "Intento %d/%d falló por error transitorio: %s",
                attempt, max_retries, exc,
            )
            if attempt < max_retries:
                wait = 2 ** (attempt - 1)
                logger.info("Reintentando en %d segundo(s)...", wait)
                await asyncio.sleep(wait)
        except LLMProviderError:
            raise

    raise LLMProviderError(
        f"Fallaron todos los {max_retries} intentos. Último error: {last_exception}"
    ) from last_exception
