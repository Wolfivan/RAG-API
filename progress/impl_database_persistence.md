# Reporte de implementación — Feature #2: database_persistence_layer

## Archivos creados

| Archivo | Descripción |
|---|---|
| `app/core/__init__.py` | Paquete vacío |
| `app/core/config.py` | `Settings` con pydantic-settings desde .env |
| `app/core/exceptions.py` | Excepciones de dominio: RAGError, DatabaseError, ConversationNotFoundError, etc. |
| `app/database/__init__.py` | Paquete vacío |
| `app/database/connection.py` | Engine async + `async_session_factory` + `get_session` (FastAPI dependency) |
| `app/database/models.py` | ORM: `Conversation` + `Message` (SQLAlchemy 2.0 declarative, UUID PKs) |
| `app/database/repository.py` | CRUD: `create_conversation`, `save_message`, `get_conversation_history`, `get_conversation_by_id`, `list_conversations_by_user` |
| `app/models/__init__.py` | Paquete vacío |
| `app/models/chat.py` | Schemas Pydantic: ChatRequest, ChatResponse, MessageResponse, HistoryResponse |
| `tests/test_database.py` | 8 tests con SQLite en memoria (aiosqlite) |
| `requirements.txt` | Dependencias del proyecto |

## Resumen

Se implementó la capa de persistencia completa para PostgreSQL con SQLAlchemy async:

- **Configuración:** Variables de entorno vía `pydantic-settings` con defaults para desarrollo local.
- **Modelos:** `Conversation` (id, user_id, eds_id, created_at, updated_at) y `Message` (id, conversation_id FK, role, content, user_id, eds_id, created_at) con cascade delete.
- **Repositorio:** 5 funciones CRUD asíncronas con manejo de errores tipados (`DatabaseError`, `ConversationNotFoundError`).
- **Conexión:** Engine con pool (5/10), sesión async, dependency para FastAPI.
- **Schemas:** Validación Pydantic con `from_attributes` para ORM.

## Tests ejecutables ahora

```bash
python -m pytest tests/test_database.py -v
```

8 tests que cubren:
- Creación de conversación con UUID
- Guardado y recuperación de mensajes
- Ordenamiento cronológico de mensajes
- Límite de mensajes en historial
- Error en conversación inexistente
- `get_conversation_by_id` retorna None
- Listado por usuario (multitenencia)
- Actualización de timestamp `updated_at`

## Bloqueos

- **Leve:** SQLite no soporta `DateTime(timezone=True)`. Los tests que comparan timestamps con timezone-sensitive requieren normalización a UTC. Resuelto con `.replace(tzinfo=timezone.utc)`.
- **pip install en Windows:** falló al sobrescribir `uvicorn.exe` y `websockets.exe` por bloqueo de archivos. Solución: paquetes ya estaban instalados, solo se necesitaban `aiosqlite` y `pytest-asyncio`.

## Dependencias instaladas adicionales

Para correr los tests se requiere instalar `aiosqlite` y `pytest-asyncio` (ya incluidos en `requirements.txt`).
