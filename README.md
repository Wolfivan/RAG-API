## 1. Objetivo del Proyecto
Desarrollar una API independiente basada en Python que funcione como motor de Inteligencia Artificial para el soporte de procesos internos de la empresa. El sistema utiliza una arquitectura **RAG (Retrieval-Augmented Generation)** para responder preguntas basadas exclusivamente en la documentación técnica (PDFs, Google Docs) de la compañía, manteniendo el hilo de la conversación y almacenando el historial de interacciones.

## 2. Tecnologías y Herramientas
Para garantizar flexibilidad y potencia, se han seleccionado las siguientes tecnologías:

* **Lenguaje:** Python 3.10+
* **Framework API:** [FastAPI](https://fastapi.tiangolo.com/) (Rápido, moderno y con documentación automática en Swagger).
* **Orquestador de IA:** Implementación propia con llamadas directas a la API de Gemini (o Ollama local). No se usan LangChain ni LlamaIndex.
* **Modelos de Lenguaje (LLM):** * **Principal:** Google Gemini API.
    * **Local (Opcional):** Ollama (Configurable).
* **Base de Datos Vectorial:** [Qdrant](https://qdrant.tech/) (Corriendo en Docker) para almacenar los fragmentos de documentos.
* **Base de Datos Relacional:** [PostgreSQL](https://www.postgresql.org/) para el historial de chats, usuarios y contextos (EDS).
* **Procesamiento de Documentos:** PyPDF2 + python-docx.

## 3. Arquitectura del Sistema

El sistema se divide en dos procesos clave:
1.  **Ingesta (Pipeline de Datos):** Escanea automáticamente la carpeta `/data` del proyecto, procesa los archivos PDF/Docs, los divide en fragmentos (*chunks*), genera vectores y los guarda en Qdrant.
2.  **Consulta (Chat):** Recibe la pregunta del usuario + ID de conversación, recupera el historial de Postgres, busca el contexto en Qdrant y genera la respuesta con el LLM.

## 4. Requerimientos de Instalación

### Requisitos del Sistema
* Docker y Docker Compose (Para levantar Qdrant y Postgres).
* Python 3.10 o superior instalado.
* Clave de API de Google Gemini (Google AI Studio).

### Dependencias de Python (requirements.txt)
```text
fastapi
uvicorn[standard]
sqlalchemy[asyncio]
asyncpg
pydantic
pydantic-settings
python-dotenv
qdrant-client
google-generativeai
httpx
PyPDF2
python-docx
```

Las dependencias de testing (`pytest`, `pytest-asyncio`, `aiosqlite`, `reportlab`) están en `requirements-dev.txt`.
## 5. Estructura de Carpetas Sugerida
/ai-support-api
├── /app
│   ├── /api          # Endpoints (chat, ingesta)
│   ├── /services     # Lógica de RAG y LLM
│   ├── /models       # Esquemas de base de datos (Postgres)
│   └── /database     # Conexiones a Qdrant y Postgres
├── /data             # <--- AQUÍ pones tus PDFs y Docs
├── .env              # Variables de entorno (Keys, Endpoints)
├── docker-compose.yml
├── main.py           # Punto de entrada de la API
└── README.md

## 6. Funcionalidades Clave
- Contexto Persistente: Uso de conversation_id para no perder el hilo de la charla.
- Multitenencia Básica: Filtrado de logs por Usuario y EDS (Estación de Servicio).
- Ingesta Automática: Script para sincronizar la carpeta local /data con la base vectorial.
- Seguridad: La API es privada y solo accesible desde el Web Service de la empresa.

## 7. Variables de Entorno (.env)
- Es necesario configurar un archivo .env con los siguientes parámetros:

| Variable | Descripción |
|----------|-------------|
| `GEMINI_API_KEY` | Tu llave de Google |
| `POSTGRES_URL` | Conexión a la base de historial |
| `QDRANT_URL` | Dirección del contenedor de Qdrant |
| `USE_OLLAMA` | Booleano para alternar entre nube y local |
| `DATA_DIR` | Carpeta donde se almacenan los documentos |
| `COLLECTION_NAME` | Nombre de la colección en Qdrant |
| `CHUNK_SIZE` | Tamaño de los fragmentos de texto |
| `CHUNK_OVERLAP` | Solapamiento entre fragmentos |
| `EMBEDDING_MODEL` | Modelo de embeddings |
| `LLM_MODEL` | Modelo de lenguaje (Gemini) |
| `OLLAMA_MODEL` | Modelo local de Ollama |
| `LLM_TEMPERATURE` | Temperatura del modelo |
| `MAX_RETRIES` | Reintentos ante fallos |
| `LOG_LEVEL` | Nivel de logging |
| `LOG_DIR` | Directorio de logs |
| `SYSTEM_PROMPT` | Prompt del sistema |

## 8. Endpoints de la API

La API expone los siguientes endpoints. Todos los cuerpos de solicitud y respuesta están en formato JSON.

### 8.1 Health Check

```
GET /health
```

Verifica que el servicio esté operativo.

**Respuesta:** `200 OK`
```json
{"status": "ok"}
```

**Ejemplo:**
```bash
curl http://localhost:8000/health
```

---

### 8.2 Chat — Enviar Mensaje

```
POST /chat
```

Procesa un mensaje del usuario: recupera contexto de los documentos en Qdrant, historial de la conversación en PostgreSQL y genera una respuesta con el LLM (Gemini u Ollama).

**Body:**
| Campo | Tipo | Obligatorio | Descripción |
|-------|------|-------------|-------------|
| `message` | string | sí | Mensaje del usuario |
| `user_id` | string | sí | Identificador del usuario |
| `eds_id` | string | sí | Estación de Servicio (EDS) |
| `conversation_id` | UUID | no | ID de conversación existente para continuar el hilo. Si se omite, se crea una nueva. |

**Respuesta:** `200 OK`
```json
{
  "response": "Respuesta generada por la IA basada en la documentación...",
  "conversation_id": "a1b2c3d4-...-e5f6g7h8"
}
```

**Errores:** `404` (conversación no encontrada), `503` (error del proveedor LLM), `500` (error de base de datos)

**Ejemplos:**
```bash
# Nueva conversación
curl -X POST http://localhost:8000/chat \
  -H "Content-Type: application/json" \
  -d '{
    "message": "¿Cómo configuro el sistema de turnos?",
    "user_id": "jperez",
    "eds_id": "EDS-001"
  }'

# Continuar conversación existente
curl -X POST http://localhost:8000/chat \
  -H "Content-Type: application/json" \
  -d '{
    "message": "¿Y qué más necesito saber?",
    "user_id": "jperez",
    "eds_id": "EDS-001",
    "conversation_id": "a1b2c3d4-...-e5f6g7h8"
  }'
```

---

### 8.3 Obtener Historial de Conversación

```
GET /history/{conversation_id}
```

Recupera los mensajes de una conversación existente. Verifica que la conversación pertenezca al usuario solicitante.

**Query Parameters:**
| Parámetro | Tipo | Obligatorio | Descripción |
|-----------|------|-------------|-------------|
| `user_id` | string | sí | Valida pertenencia del usuario |
| `limit` | int | no | Máximo de mensajes a devolver (1-100, default: 10) |

**Respuesta:** `200 OK`
```json
{
  "conversation_id": "a1b2c3d4-...-e5f6g7h8",
  "messages": [
    {
      "id": "msg-uuid",
      "conversation_id": "a1b2c3d4-...-e5f6g7h8",
      "role": "user",
      "content": "¿Cómo configuro el sistema de turnos?",
      "user_id": "jperez",
      "eds_id": "EDS-001",
      "created_at": "2025-05-26T10:30:00"
    }
  ]
}
```

**Errores:** `404` (conversación no encontrada), `403` (la conversación no pertenece al usuario), `500` (error de base de datos)

**Ejemplo:**
```bash
curl "http://localhost:8000/history/a1b2c3d4-...-e5f6g7h8?user_id=jperez&limit=20"
```

---

### 8.4 Listar Sesiones de un Usuario

```
GET /sessions/{user_id}
```

Lista las conversaciones de un usuario con filtros opcionales por EDS y rango de fechas.

**Query Parameters:**
| Parámetro | Tipo | Obligatorio | Descripción |
|-----------|------|-------------|-------------|
| `eds_id` | string | no | Filtrar por Estación de Servicio |
| `start_date` | string (ISO8601) | no | Filtrar desde esta fecha |
| `end_date` | string (ISO8601) | no | Filtrar hasta esta fecha |

**Respuesta:** `200 OK`
```json
{
  "sessions": [
    {
      "id": "conv-uuid",
      "user_id": "jperez",
      "eds_id": "EDS-001",
      "created_at": "2025-05-26T10:00:00",
      "updated_at": "2025-05-26T10:35:00"
    }
  ]
}
```

**Ejemplo:**
```bash
# Todas las sesiones de un usuario
curl "http://localhost:8000/sessions/jperez"

# Con filtros
curl "http://localhost:8000/sessions/jperez?eds_id=EDS-001&start_date=2025-05-01T00:00:00&end_date=2025-05-31T23:59:59"
```

---

### 8.5 Disparar Ingesta de Documentos

```
POST /ingest/trigger
```

Dispara la ingesta de documentos en segundo plano. Escanea la carpeta `/data`, procesa PDFs y DOCXs, genera embeddings y los sube a Qdrant. La ejecución es asíncrona: el endpoint retorna inmediatamente con `202 Accepted`.

**Query Parameters:**
| Parámetro | Tipo | Obligatorio | Descripción |
|-----------|------|-------------|-------------|
| `data_dir` | string | no | Ruta alternativa a la carpeta de documentos (por defecto usa la configurada en `.env`) |

**Respuesta:** `202 Accepted`
```json
{
  "status": "accepted",
  "message": "Ingesta iniciada en segundo plano"
}
```

**Ejemplo:**
```bash
curl -X POST http://localhost:8000/ingest/trigger

# Con ruta personalizada
curl -X POST "http://localhost:8000/ingest/trigger?data_dir=/ruta/personalizada/documentos"
```

---

### 8.6 Estado de la Última Ingesta

```
GET /ingest/status
```

Retorna el resultado de la última ingesta ejecutada.

**Respuesta** (sin ingestas previas): `200 OK`
```json
{
  "status": "no_data",
  "message": "No se ha ejecutado ninguna ingesta aún"
}
```

**Respuesta** (ingesta completada): `200 OK`
```json
{
  "status": "completed",
  "total_files": 5,
  "total_chunks": 230,
  "total_inserted": 228,
  "errors": [],
  "processed_files": ["manual_operativo.pdf", "procedimientos.docx"]
}
```

El campo `status` puede ser `"completed"` o `"completed_with_errors"` si algunos archivos fallaron.

**Ejemplo:**
```bash
curl http://localhost:8000/ingest/status
```

---

### 8.7 Métricas de Uso

```
GET /metrics
```

Retorna métricas de uso de la API: total de solicitudes, errores y desglose por endpoint y tipo de error.

**Respuesta:** `200 OK`
```json
{
  "total_requests": 150,
  "total_errors": 3,
  "requests_by_endpoint": {
    "/chat": 80,
    "/health": 50,
    "/history/{conversation_id}": 15,
    "/ingest/trigger": 3,
    "/ingest/status": 2
  },
  "errors_by_type": {
    "404": 2,
    "503": 1
  }
}
```

**Ejemplo:**
```bash
curl http://localhost:8000/metrics
```