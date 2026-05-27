# Bitácora histórica (append-only)

> Cada vez que se cierra una sesión, su resumen se añade aquí.
> No edites entradas anteriores. Solo añades al final.

---

## 2026-04-20 — Bootstrap del proyecto
- **Agente:** humano (Ivan)
- **Cambios:** estructura inicial del arnés (AGENTS.md, init.sh, feature_list.json, docs/).
- **Resultado:** entorno listo. `./init.sh` verde.

## 2026-05-25 — Feature #1: infrastructure_setup
- **Agente:** líder → implementer → reviewer
- **Cambios:**
  - `docker-compose.yml` creado con PostgreSQL 15 + Qdrant + volúmenes + red compartida
  - `.env.example` creado con 7 variables de entorno
  - `init.sh` actualizado: soporte docker-compose v1/v2, `python` en vez de `python3`, detección de SO para activación de virtualenv
  - `tests/test_infrastructure.py` creado con 13 tests (11 pasan sin Docker, 2 saltados)
  - `.gitignore` creado (__pycache__, .pytest_cache, venv, .env)
  - `feature_list.json`: project corregido a "rag-api"
  - Tests legacy de notes-cli eliminados
- **Bloqueos:** Docker no instalado en el equipo. Tests de conectividad real quedan pendientes.
- **Resultado:** ✅ 11 tests passing, 2 skipped. Reviewer approved (C1-C5 ✅).

## 2026-05-25 — Feature #2: database_persistence_layer
- **Agente:** líder → implementer → reviewer
- **Cambios:**
  - `app/core/config.py` — Settings desde .env con pydantic-settings
  - `app/core/exceptions.py` — Excepciones de dominio (RAGError, DatabaseError, ConversationNotFoundError)
  - `app/database/connection.py` — SQLAlchemy async engine + session factory
  - `app/database/models.py` — ORM: Conversation + Message (SQLAlchemy 2.0, UUID PKs)
  - `app/database/repository.py` — CRUD: create_conversation, save_message, get_history, etc.
  - `app/models/chat.py` — Schemas Pydantic (ChatRequest, ChatResponse, MessageResponse, HistoryResponse)
  - `tests/test_database.py` — 12 tests con SQLite en memoria
  - `requirements.txt` — Dependencias del proyecto
- **Resultado:** ✅ 23 tests passing (12 persistence + 11 infra), 2 skipped (Docker). Reviewer approved.

## 2026-05-25 — Feature #3: vector_ingestion_service
- **Agente:** opencode
- **Cambios:**
  - `app/database/vector_store.py` — Qdrant wrapper: ensure_collection, upsert_points, search
  - `app/services/document_parser.py` — scan_data_directory, extract_text (PDF/DOCX), chunk_text con solapamiento
  - `app/services/embedding_service.py` — EmbeddingProvider abstracto + GeminiEmbeddingProvider + OllamaEmbeddingProvider + factory
  - `app/services/ingestion_service.py` — IngestionService: orquesta scan → parse → chunk → embed → upsert
  - `app/api/ingestion.py` — POST /ingest/trigger (BackgroundTask), GET /ingest/status
  - `app/main.py` — FastAPI app con router de ingesta + /health
  - `app/__init__.py`, `app/api/__init__.py`, `app/services/__init__.py` — packages
  - `pytest.ini` — configuración asyncio_mode = auto
  - `config.py` + `.env.example` + `requirements.txt` actualizados con vars de ingesta
  - `tests/test_ingestion.py` — 21 tests (unitarios + integración API)
- **Resultado:** ✅ 44 tests passing (21 nuevos + 23 previos), 2 skipped (Docker).

## 2026-05-25 — Feature #4: llm_orchestrator
- **Agente:** opencode
- **Cambios:**
  - `app/core/config.py` — agregadas llm_model, ollama_model, llm_temperature, max_retries, system_prompt
  - `app/services/llm_service.py` — LLMProvider ABC + GeminiLLMProvider + OllamaLLMProvider + factory + retry exponencial
  - `.env.example` + `tests/test_infrastructure.py` — nuevas variables LLM
  - `tests/test_llm_service.py` — 14 tests (factory, Gemini, Ollama, retry, streaming, abstract)
- **Resultado:** ✅ 56 tests passing (14 nuevos + 42 previos), 2 skipped (Docker).

## 2026-05-25 — Feature #5: chat_endpoint_logic
- **Agente:** opencode
- **Cambios:**
  - `app/services/chat_service.py` — ChatService: orquesta flujo completo del chat (conversación → historial → RAG → LLM → persistencia)
  - `app/api/chat.py` — POST /chat con singletons, Depends, manejo de errores HTTP (503/404/500)
  - `app/main.py` — chat_router registrado
  - `tests/test_chat.py` — 15 tests (6 unitarios ChatService + 5 API integración + 4 Pydantic validation)
- **Detalle técnico:** El ChatService integra todos los módulos previos (repository, vector_store, embedding_service, llm_service) en un flujo coherente. El endpoint responde con 200 OK, 422 (validación), 503 (LLM caído), 500 (error DB).
- **Resultado:** ✅ 71 tests passing (15 nuevos + 56 previos), 2 skipped (Docker).

## 2026-05-25 — Feature #6: history_retrieval_api
- **Agente:** opencode
- **Cambios:**
  - `app/models/chat.py` — +SessionSummary, +SessionsResponse schemas Pydantic
  - `app/database/repository.py` — list_conversations_by_user con filtros eds_id, start_date, end_date
  - `app/api/history.py` — GET /history/{conversation_id} (validación 403 de pertenencia) + GET /sessions/{user_id} (filtros opcionales)
  - `app/main.py` — history_router registrado
  - `tests/test_history.py` — 13 tests (5 repository filters + 3 API history + 3 API sessions + 2 Pydantic schemas)
- **Detalle técnico:** Los endpoints consultan la capa de persistencia directamente vía repository. El GET /history valida que el conversation_id pertenezca al user_id solicitante (403 si no coincide). GET /sessions acepta filtros por EDS y rango de fechas.
- **Resultado:** ✅ 84 tests passing (13 nuevos + 71 previos), 2 skipped (Docker).

## 2026-05-25 — Feature #7: logging_and_monitoring
- **Agente:** opencode
- **Cambios:**
  - `app/core/config.py` — +log_level, +log_dir settings
  - `app/core/logging_config.py` — setup_logging(): archivo `logs/YYYY-MM-DD.txt` + consola, idempotente
  - `app/core/metrics.py` — Metrics: contadores thread-safe de requests y errores por endpoint
  - `app/core/middleware.py` — RequestMetricsMiddleware: cuenta requests y errores 4xx/5xx
  - `app/api/metrics.py` — GET /metrics: expone snapshot JSON
  - `app/main.py` — setup_logging(), middleware, metrics_router registrados
  - `app/database/repository.py` — +logger con info/error en cada operación
  - `app/api/history.py` — +logger en consultas de historial
  - `app/database/connection.py` — +logger declarado
  - `.env.example` — +LOG_LEVEL, +LOG_DIR
  - `.gitignore` — +logs/
  - `tests/test_logging.py` — 4 tests (directorio, archivo, contenido, idempotencia)
  - `tests/test_metrics.py` — 5 tests (recolector + endpoint)
- **Resultado:** ✅ 93 tests passing (9 nuevos + 84 previos), 2 skipped (Docker).

---

## 2026-05-25 — Features #8 y #12: fix_table_creation_on_startup + add_lifespan_shutdown
- **Agente:** opencode
- **Cambios:**
  - `app/main.py` — Agregado `@asynccontextmanager lifespan` con startup (create_all vía engine.begin() + run_sync) y shutdown (engine.dispose() + VectorStore.close())
  - `FastAPI(lifespan=lifespan)` registrado en la app
  - Startup captura errores de conexión con logger.warning sin crashear
  - `tests/test_lifespan.py` — 7 tests (app instance, lifespan type, health endpoint, graceful DB failure, shutdown error handling, create_all call verification, engine.dispose call verification)
- **Resultado:** ✅ 100 tests passing (7 nuevos + 93 previos), 2 skipped (Docker).

## 2026-05-25 — Feature #10: fix_async_blocking_calls
- **Agente:** opencode
- **Cambios:**
  - `app/services/embedding_service.py` — `generate_embedding` convertido a `async def` en ABC y ambos providers (Gemini usa `run_in_executor`, Ollama usa `httpx.AsyncClient`)
  - `app/database/vector_store.py` — `VectorStore.search` convertido a `async def` con `run_in_executor`
  - `app/services/llm_service.py` — `LLMProvider.generate` convertido a `async def`; Gemini usa `generate_content_async`; Ollama usa `httpx.AsyncClient`; `_with_retry` renombrado a `_async_with_retry` con `asyncio.sleep()`
  - `app/services/chat_service.py` — Agregados `await` en calls a `generate_embedding`, `search` y `generate`
  - `app/services/ingestion_service.py` — `run_ingest` convertido a `async def`
  - `app/api/ingestion.py` — Migrado de `BackgroundTasks` a `asyncio.create_task()` para background async
  - `tests/test_chat.py` — Mocks actualizados a `async def`; uso de `AsyncMock`
  - `tests/test_llm_service.py` — Tests de Gemini/Ollama/retry migrados a async
  - `tests/test_ingestion.py` — `MockEmbeddingProvider` + tests de ingesta migrados a async
- **Resultado:** ✅ 100 tests passing, 2 skipped (Docker). Sin regresiones.

## 2026-05-25 — Feature #11: clean_unused_dependencies
- **Agente:** opencode
- **Cambios:**
  - `requirements.txt` — Eliminados: `psycopg2-binary` (muerto), `requests` (reemplazado por httpx), `aiosqlite`/`pytest`/`pytest-asyncio`/`reportlab` (movidos a dev). Agregado: `httpx` (dependencia real de producción).
  - `requirements-dev.txt` — Creado con `pytest`, `pytest-asyncio`, `aiosqlite`, `reportlab` (incluye `-r requirements.txt`)
  - `README.md` — Sección de dependencias sincronizada con `requirements.txt`
  - `init.sh` — Agregada instalación de `requirements-dev.txt` si existe
- **Resultado:** ✅ 100 tests passing, 2 skipped (Docker).

## 2026-05-25 — Feature #9: fix_readme_langchain_references
- **Agente:** opencode
- **Cambios:**
  - `README.md` — Sección 2: reemplazadas referencias a LangChain/LlamaIndex por implementación propia con llamadas directas a Gemini/Ollama
  - `README.md` — Sección 4: lista de dependencias actualizada para coincidir con `requirements.txt` (sin langchain/langchain-google-genai)
  - `README.md` — Sección 7: tabla de variables de entorno ampliada con todas las variables reales del proyecto
  - `docs/architecture.md` — Punto 5: reemplazada referencia a `notes.json` por principio de persistencia transaccional
  - `feature_list.json` — Verificada descripción del proyecto (ya correcta)
- **Resultado:** ✅ 100 tests passing, 2 skipped (Docker). Sin regresiones.

---

## 2026-05-26 — Feature #14: migrate_google_generativeai_to_google_genai
- **Agente:** opencode (big-pickle)
- **Cambios:**
  - `requirements.txt` — `google-generativeai>=0.7.0` reemplazado por `google-genai>=2.6.0`
  - `app/services/embedding_service.py` — `GeminiEmbeddingProvider` reescrito: usa `google.genai.Client` con `client.aio.models.embed_content()` en vez de `genai.embed_content()`
  - `app/services/llm_service.py` — `GeminiLLMProvider` reescrito: usa `client.aio.models.generate_content()` con `GenerateContentConfig` en vez de `GenerativeModel.generate_content_async()`; streaming con `generate_content_stream()`
  - `app/core/config.py` — Default `embedding_model` cambiado de `"models/embedding-001"` a `"text-embedding-004"` (sin prefijo `models/`)
  - `.env.example` — `EMBEDDING_MODEL` actualizado sin el prefijo `models/`
  - `check_models.py` — Reescribe con `google.genai` en vez de `google.generativeai`
  - `tests/test_llm_service.py` — 2 tests actualizados para mockear `client.aio.models.generate_content` en vez del antiguo `_build_model`
  - `google-generativeai` desinstalado del entorno
- **Causa:** El paquete `google-generativeai==0.8.6` está oficialmente deprecado por Google (FutureWarning explícito). Los endpoints de embeddings ya no respondían (error 404 en modelos `text-embedding-004` y `embedding-001`).
- **Resultado:** ✅ 100 tests passing, 2 skipped (Docker). Sin regresiones.

## 2026-05-26 — Feature #16: fix_embedding_direct_rest_v1
- **Agente:** opencode (big-pickle)
- **Cambios:**
  - `feature_list.json` — Agregada tarea #16. Corregidos duplicados de ids 15/16.
  - `app/services/embedding_service.py` — `GeminiEmbeddingProvider` reescrito: eliminado `google.genai.Client`, reemplazado por REST directo a `v1/models/{model}:embedContent` con `httpx.AsyncClient`.
- **Causa:** El SDK google-genai llama internamente a `v1beta/...:batchEmbedContents`, que no soporta `text-embedding-004` (error 404). La llamada REST directa a `v1` soluciona el problema.
- **Resultado:** ✅ 100 tests passing, 2 skipped (Docker). Sin regresiones.

## 2026-05-26 — Feature #17: fix_embedding_model_deprecated_text_embedding_004
- **Agente:** opencode (big-pickle)
- **Cambios:**
  - `app/core/config.py` — Default `embedding_model` cambiado de `"text-embedding-004"` a `"gemini-embedding-001"`.
  - `app/services/embedding_service.py` — Payload incluye `"outputDimensionality": 768` para truncar embedding Matryoshka a 768 dims (compatible con colección Qdrant existente). `_dims` se mantiene en 768.
  - `.env.example` — `EMBEDDING_MODEL` actualizado a `"gemini-embedding-001"`.
  - `.env` — `EMBEDDING_MODEL` actualizado a `"gemini-embedding-001"`.
- **Causa:** Google deprecó `text-embedding-004` en early 2026 y ahora responde 404 en `embedContent`. El modelo de reemplazo GA es `gemini-embedding-001` con Matryoshka Representation Learning.
- **Resultado:** ✅ 100 tests passing, 2 skipped (Docker). Sin regresiones.

## 2026-05-26 — Feature #17 (continuación): catch-all de excepciones en chat y vector_store
- **Agente:** opencode (big-pickle)
- **Cambios:**
  - `app/database/vector_store.py` — `except UnexpectedResponse` ampliado a `except (UnexpectedResponse, Exception)` para que cualquier error en Qdrant sea envuelto en `VectorStoreError` en vez de propagarse como excepción no capturada.
  - `app/api/chat.py` — Agregado `except Exception as exc:` final con `logger.exception()` para capturar cualquier excepción imprevista, loguearla con stack trace y retornar 500 con mensaje descriptivo.
- **Causa:** Una excepción no capturada (tipo no contemplado en los 3 catch del endpoint) producía `500 Internal Server Error` genérico de FastAPI sin log visible, imposibilitando el diagnóstico.
- **Resultado:** ✅ 100 tests passing, 2 skipped (Docker). Sin regresiones.

## 2026-05-26 — Feature #17 (3ra iteración): catch-all de excepciones en endpoint y vector_store
- **Agente:** opencode (big-pickle)
- **Inicio:** 15:30
- **Plan:**
  1. Arreglar agujero en catch de excepciones en vector_store.py search().
  2. Arreglar agujero en catch de excepciones en chat_api.py.
  3. Ejecutar tests.
- **Bitácora:**
  - vector_store.py:91 — `except UnexpectedResponse` → `except (UnexpectedResponse, Exception)`.
  - chat_api.py:64-65 — agregado `except Exception as exc:` final con `logger.exception()`.
  - 100 tests passing, 2 skipped.
- **Resultado:** ✅ 100 tests passing, 2 skipped (Docker). Sin regresiones.

## 2026-05-26 — Feature #18: migrate_llm_direct_rest_v1
- **Agente:** opencode (big-pickle)
- **Inicio:** 16:00
- **Plan:**
  1. Reescribir GeminiLLMProvider con REST directo v1 (generate + generate_stream).
  2. Actualizar config.py: llm_model default a gemini-2.5-flash-lite.
  3. Actualizar .env.example y .env con nuevo modelo.
  4. Actualizar tests (mocks httpx en vez de google-genai SDK).
  5. Eliminar google-genai de requirements.txt.
  6. Ejecutar tests.
- **Bitácora:**
  - `llm_service.py` — GeminiLLMProvider reescrito: usa httpx.AsyncClient con POST a v1/models/{model}:generateContent y stream a v1/models/{model}:streamGenerateContent con SSE. Eliminado import de google.genai.
  - `config.py` — llm_model default: `"gemini-1.5-flash"` → `"gemini-2.5-flash-lite"`.
  - `.env.example` — LLM_MODEL actualizado.
  - `.env` — LLM_MODEL actualizado.
  - `tests/test_llm_service.py` — Tests de Gemini migrados a mocks de httpx (post/raise_for_status/json) en vez de mock de google-genai SDK.
  - `requirements.txt` — google-genai>=2.6.0 eliminado.
  - 100 tests passing, 2 skipped.
- **Causa:** El SDK google-genai llama internamente a v1beta/...:generateContent, donde Google depreca modelos primero. gemini-1.5-flash ya daba 404 en v1beta. REST directo a v1 elimina esta dependencia.
- **Resultado:** ✅ 100 tests passing, 2 skipped (Docker). Sin regresiones.

---

## Sesión: 2026-05-26 — fix_llm_400_error (id=19)

- **Feature:** fix_llm_400_error — Corregir error 400 en GeminiLLMProvider al migrar a REST v1
- **Plan:**
  1. Mejorar error handling en `_do_generate` y `generate_stream`: capturar `httpx.HTTPStatusError` antes del genérico, loggear `response.text`.
  2. Eliminar `systemInstruction` y `generationConfig` del payload (system prompt ya viaja en `contents` via `_build_prompt`).
  3. Cambiar default LLM de `gemini-2.5-flash-lite` a `gemini-1.5-flash` (modelo probado en Gemini API v1).
  4. Actualizar .env.example.
  5. Actualizar tests: verificar payload limpio + test HTTP 400 con body.
- **Bitácora:**
  - `llm_service.py:_do_generate` — payload eliminado: `systemInstruction` y `generationConfig`. Agregado `except httpx.HTTPStatusError` que loggea `response.text`.
  - `llm_service.py:generate_stream` — payload limpio. Agregado `except httpx.HTTPStatusError` con log.
  - `config.py` — `llm_model` default: de `"gemini-2.5-flash-lite"` a `"gemini-1.5-flash"`.
  - `.env.example` — LLM_MODEL actualizado a `gemini-1.5-flash`.
  - `tests/test_llm_service.py` — `test_gemini_provider_generate_returns_text` ahora verifica ausencia de `systemInstruction` y `generationConfig` en payload. Nuevo test `test_gemini_provider_generate_raises_on_http_400` verifica que el body del error se propaga en `LLMProviderError`.
- **Causa:** El modelo `gemini-2.5-flash-lite` no está disponible en Gemini API v1 (`generativelanguage.googleapis.com`). Además, `systemInstruction` se enviaba duplicado (en payload y dentro de `contents`), lo que causaba 400. El error handling previo no loggeaba el body del error HTTP, imposibilitando el diagnóstico.
- **Resultado:** ✅ 101 tests passing, 2 skipped (Docker). Sin regresiones.

---

## Sesión: 2026-05-26 — fix_qdrant_search_to_query_points (id=21)

- **Feature:** fix_qdrant_search_to_query_points — Corregir método search→query_points en VectorStore para qdrant-client>=1.18
- **Plan:**
  1. Marcar task id:21 como in_progress
  2. Actualizar progress/current.md
  3. `vector_store.py`: `self.client.search()` → `self.client.query_points()`, `query_vector=` → `query=`, `for hit in results` → `for hit in results.points`
  4. Ejecutar pytest
  5. Cerrar sesión
- **Bitácora:**
  - `app/database/vector_store.py:81-89` — 3 cambios: `.search(` → `.query_points(`, `query_vector=` → `query=`, `results` → `results.points`.
  - `feature_list.json` — Task id:21 marcada como `in_progress` → `done`.
  - `progress/current.md` — Actualizado y luego limpiado.
- **Causa:** `qdrant-client==1.18.0` eliminó el método `.search()` (deprecado). El reemplazo es `.query_points()` que retorna `QueryResponse.points` en vez de `list[ScoredPoint]` directamente.
- **Resultado:** ✅ 101 tests passing, 2 skipped (Docker). Sin regresiones.

---

## Sesión: 2026-05-26 — add_retrieval_debug_logging (id=20)

- **Feature:** add_retrieval_debug_logging — Agregar logging de depuración para el retrieval de Qdrant en el chat
- **Plan:**
  1. Agregar tarea id:20 a feature_list.json
  2. Actualizar progress/current.md
  3. Editar chat_service.py — logging INFO post-retrieval (count, score, source, snippet ~80 chars)
  4. Instalar dependencias y ejecutar tests
  5. Marcar como done y cerrar sesión
- **Bitácora:**
  - `app/services/chat_service.py:61-76` — Agregado bloque de logging INFO tras `vector_store.search()`: si hay resultados, muestra count, y por cada resultado: `[N] score=0.xxx | archivo.pdf | "snippet..."`; si no hay resultados, loggea mensaje claro.
  - `implementarion_plan.md` — Creado como documento de referencia del plan.
  - `feature_list.json` — Task id:20 (add_retrieval_debug_logging) marcada como `in_progress` → `done`.
  - `progress/current.md` — Actualizado con feature, plan, bitácora.
  - venv creado, dependencias instaladas.
  - 101 tests passing, 2 skipped (Docker). Sin regresiones.
- **Resultado:** ✅ 101 tests passing, 2 skipped (Docker). Sin regresiones.
