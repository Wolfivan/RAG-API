# Verificación — Cómo demostrar que el trabajo funciona

> Regla de oro: **el agente no dice "funciona", lo demuestra**.
> Toda feature termina con evidencia ejecutable, no con afirmaciones.
> En un sistema de IA, la verificación incluye la calidad de la respuesta y la correcta recuperación del contexto.

## Niveles de verificación

### Nivel 1 — Tests unitarios (obligatorio)

Toda función pública en `app/` tiene al menos un test en `tests/` que:

1. Cubre el camino feliz.
2. Cubre al menos un camino de error si la función puede fallar.
3. Verifique que los modelos de **Pydantic** validan correctamente los JSON de entrada (User, EDS, ConversationId).
4. Compruebe que la lógica de "limpieza" de texto para el RAG funciona.

Comando:
```bash
pytest tests/unit -v
```

### Nivel 2 — Test de integración de API (obligatorio para endpoints)

Los endpoints de FastAPI se verifican usando el `TestClient` y simulando peticiones reales. Se debe verificar que el flujo de base de datos (Postgres) funciona sin errores:

```python
from fastapi.testclient import TestClient
from app.main import app

client = TestClient(app)

def test_chat_creation_persists_in_db():
    payload = {
        "user": "test_user",
        "eds": "eds_01",
        "message": "Hola mundo"
    }
    response = client.post("/chat", json=payload)
    assert response.status_code == 200
    data = response.json()
    assert "conversation_id" in data
    assert "response" in data
```

### Nivel 3 — Smoke test del RAG (obligatorio para ingesta y búsqueda)

Antes de dar por terminada la tarea de "Ingesta", se debe probar el flujo completo: Meter un archivo en `/data`-> Indexar -> Preguntar algo específico de ese archivo.

Bash

```bash
# 1. Copiar archivo de prueba
cp docs/norma_ciberseguridad.pdf ./data/

# 2. Ejecutar script de ingesta
python3 -m app.scripts.ingest_data

# 3. Consultar a la API sobre un dato específico del PDF
curl -X POST http://localhost:8000/chat \
     -H "Content-Type: application/json" \
     -d '{"message": "¿Qué dice la norma de ciberseguridad sobre el firewall?", "user": "admin"}'
```

## Anti-patrones (no hacer)

- ❌ **"El bot respondió bien en mi PC."** → Falta un test de integración que valide el guardado en Postgres y el retrieval en Qdrant.
- ❌ **Mockear la base de datos vectorial por completo.** → El test de integración debe usar la instancia de Qdrant levantada por Docker para asegurar compatibilidad de esquemas.
- ❌ **Ignorar el conversation_id.** → No verificar que dos mensajes seguidos mantienen el hilo en la base de datos es un fallo de nivel 2.
- ❌ **Marcar como done sin archivos en /data.** → El RAG no existe si no hay evidencia de que leyó documentos reales. 

## Verificación final de infraestructura
Antes de realizar un commit o cerrar una tarea, el entorno Docker debe estar sano:

```bash
docker-compose ps            # Todos los servicios deben decir 'Up'
./init.sh                    # Debe terminar con exit code 0
```

Si los contenedores de Postgres o Qdrant están en bucle de reinicio (restarting), la tarea tiene estado `blocked` y no puede marcarse como completada.

