# Convenciones de código

> Homogeneidad extrema. La IA predice mejor cuando el repositorio se parece
> a sí mismo en todas partes.

## Estilo Python

- **Versión:** Python 3.10+ (uso de | para tipos y list[str] nativo).
- **Formato:** PEP 8. Líneas máximo 100 caracteres.
- **Async:** Se prefiere async def para todos los endpoints de FastAPI y métodos de IO (bases de datos, peticiones a Gemini).
- **Imports:** 
    1. Librerías estándar (stdlib).
    2. Librerías de terceros (FastAPI, LangChain, etc.).
    3. Módulos locales del proyecto.
Una línea por módulo. Orden alfabético dentro de cada grupo.
- **Strings:** Comillas dobles "..." siempre. Comillas simples solo para escapar comillas dobles dentro.
- **Interpolación:** Usar f-strings exclusivamente. Queda prohibido el uso de .format() o %.

## Nombres

| Tipo                    | Convención        | Ejemplo               |
|-------------------------|-------------------|-----------------------|
| Módulos / Paquetes          | `snake_case`      | `chat_service.py`             |
| Clases (Modelos, Servicios) | `PascalCase`      | `VectorStore`                |
| Funciones / variables   | `snake_case`      | `get_conversation_history`          |
| Constantes              | `UPPER_SNAKE`     | `MAX_CONTEXT_TOKENS`  |
| Privadas                | prefijo `_`       | `_generate_embedding`       |
| Schemas (Pydantic)        | Sufijo `Request` / `Response`       | `ChatRequest`       |

## Estructura de archivo

Cada archivo en `app/` empieza con:

```python
"""Módulo encargado de la lógica de recuperación de vectores en Qdrant."""
from __future__ import annotations

# stdlib
import os
import logging

# terceros
from fastapi import HTTPException
from qdrant_client import QdrantClient

# locales
from app.models.chat import ChatMessage
from app.core.config import settings
```

## Tests

- **Ubicación:** Un archivo de test por módulo: tests/test_<módulo>.py.
- **Herramienta:** pytest con httpx para pruebas de integración de la API.
- **Aislamiento:** Cada test debe ser independiente. Usar fixtures para limpiar colecciones temporales en Qdrant o tablas en Postgres.
- **Nomenclatura:** test_<acción>_<resultado_esperado>, ej: test_search_returns_empty_when_no_context_found.

## Manejo de errores

Definir excepciones de dominio en `app/core/exceptions.py`:

```python
class RAGError(Exception):
    """Base para errores del sistema RAG."""

class LLMProviderError(RAGError):
    """Lanzada cuando Gemini u Ollama fallan."""

class DocumentIngestionError(RAGError):
    """Lanzada cuando un PDF en /data no puede ser procesado."""
```

Regla de oro: Los errores de infraestructura (base de datos caída, API Key inválida) se capturan en la capa de servicios y se transforman en una `HTTPException` de FastAPI para el cliente. Nunca devolver un error 500 plano con el stack trace.

## Comentarios

- **No escribir** comentarios por defecto. El código debe ser lo suficientemente claro mediante nombres de variables y funciones.
- **Docstrings:** Obligatorios en clases de servicio y funciones complejas para explicar parámetros y retornos.
- **Excepción:** Se permiten comentarios para explicar el "por qué" de una decisión técnica extraña (ej. un workaround para una versión específica de una librería).


## Tipado (Type Hinting)

El uso de tipos es obligatorio en todas las firmas de funciones y métodos. Ayuda a la legibilidad y previene errores en tiempo de ejecución.

```python
async def get_relevant_context(query: str, limit: int = 3) -> list[str]:
    # Lógica aquí
    pass
```