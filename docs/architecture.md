# Arquitectura — Qué significa "hacer un buen trabajo"

> Este documento define el estándar de calidad. Los agentes revisores
> evalúan código contra este archivo. Si no está aquí, no es un requisito.

## Principios de Diseño

1. **Capas claras.** El proyecto tiene tres capas y solo tres:
   - API Layer (FastAPI): Solo maneja peticiones, validación de esquemas (Pydantic) y respuestas HTTP. No contiene lógica de negocio ni consultas a la base de datos.
   - Service Layer: Donde vive la orquestación. Coordina el RAG, consulta al LLM y gestiona el flujo de la conversación.
   - Data/Repository Layer: Abstrae la comunicación con PostgreSQL (historial) y Qdrant (vectores). El resto de la app no debe saber cómo se guardan los datos, solo que se guardan.

   No introducir capas adicionales (servicios, repositorios, ORMs) hasta que
   haya una razón concreta documentada en `feature_list.json`.

2. **Errores Explícitos y Tipados.** 
   - Prohibido el uso de try-except: pass o excepciones genéricas.
   - Cada fallo (fallo de conexión con Gemini, timeout de Qdrant, documento corrupto) debe tener un log claro y una respuesta HTTP con el código de estado correcto (422, 503, 404).

3. **Inyección de Dependencias.** Los servicios deben inyectarse (usando Depends de FastAPI). Esto permite intercambiar el motor de IA (Gemini por Ollama) sin modificar los controladores de la API.

4. **Configuración via Environment.** Cero valores "hardcodeados". Todo comportamiento (URLs, Keys, Flags de modo local/nube) debe leerse del archivo .env.

5. **Persistencia transaccional.** Las operaciones de base de datos (PostgreSQL y Qdrant) se ejecutan dentro de transacciones. Si una operación falla, se revierte para no dejar el sistema en estado inconsistente.

## Flujo de Datos (Ciclo de Vida de una Petición)

El sistema sigue un flujo lineal y predecible para garantizar que la respuesta de la IA sea contextual y veraz:

1. **Recepción:** El cliente (ASP.NET) envía message, user_id, eds_id y un conversation_id opcional.
2. **Contexto Histórico:** El sistema recupera los últimos 5-10 mensajes de PostgreSQL para dar continuidad a la charla.
3. **Recuperación Semántica (RAG):** Se genera un embedding de la pregunta y se buscan los 3 fragmentos más relevantes en Qdrant extraídos de la carpeta /data.
4. **Aumentación del Prompt:** Se construye el prompt final: [Instrucciones Sistema] + [Contexto de Documentos] + [Historial] + [Pregunta Actual].
5. **Inferencia:** Se envía el prompt al LLM configurado (Gemini o Ollama).
6. **Persistencia:** Se guarda tanto la pregunta como la respuesta en PostgreSQL antes de responder al cliente.
7. **Respuesta:** Se devuelve un JSON con el contenido y el conversation_id.

## Qué NO hacer (Anti-patrones)

- NO procesar archivos en el hilo principal: La ingesta de documentos en /data debe ser un proceso independiente o un Background Task. No bloquees la API mientras procesas un PDF de 100 páginas.
- NO exponer llaves de API en logs: Nunca imprimas el GEMINI_API_KEY o credenciales en la consola.
- NO confiar ciegamente en el LLM: El sistema siempre debe indicar que la respuesta se basa en "documentación interna". No permitas que el modelo responda sobre temas ajenos a la empresa si no están en el contexto.
- NO mezclar lógica de persistencia en el Service de IA: El servicio que habla con Gemini no debe saber nada de SQL. Debe recibir el historial ya procesado.
- NO enviar todo el historial: Evita el "bloat" de tokens. Si la conversación es muy larga, usa una ventana deslizante de mensajes.

## Criterio de Aceptación para Código Nuevo
"Un trabajo está bien hecho si el código es testeable sin levantar Docker, si las variables de entorno están documentadas y si un error en la conexión con Qdrant no tumba toda la API, sino que devuelve un error controlado."