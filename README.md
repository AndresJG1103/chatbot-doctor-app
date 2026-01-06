# Doctor Chat API

API de chat informativa construida con FastAPI y LangChain. Permite cargar un examen médico en PDF, almacenarlo en S3/DynamoDB y conversar en torno a su contenido usando modelos de OpenAI. El asistente explica parámetros y rangos de forma general y segura, sin diagnósticos ni recomendaciones clínicas (ver guía en [app/api/chat.py](app/api/chat.py)).

## Características
- Respuestas educativas y empáticas sobre exámenes médicos sin emitir diagnósticos.
- Ingesta de PDF: guarda texto y metadatos en DynamoDB, archivo en S3, con deduplicación por hash.
- Historial persistente por `conversation_id`; el PDF no se reenvía en cada mensaje.
- Respuestas en modo normal o streaming.
- Configurable por variables de entorno para OpenAI, AWS (o LocalStack/MinIO) y parámetros del modelo.

## Requisitos
- Python 3.10+
- Dependencias de desarrollo gestionadas con `pip install -e .[dev]`
- Variables de entorno configuradas (ver tabla siguiente)

### Variables principales
| Variable | Descripción |
| --- | --- |
| OPENAI_API_KEY | Clave de OpenAI obligatoria para /chat |
| OPENAI_MODEL | Modelo de chat (ej. `gpt-4o-mini`) |
| TEMPERATURE | Temperatura del modelo (float) |
| DYNAMODB_TABLE | Tabla de historial de conversación |
| DYNAMODB_DOCUMENTS_TABLE | Tabla de documentos extraídos |
| DYNAMODB_CONVERSATIONS_META_TABLE | Tabla que vincula conversación ↔ documento |
| AWS_REGION | Región AWS (o la usada por LocalStack) |
| DYNAMODB_ENDPOINT_URL | Endpoint DynamoDB (opcional, útil en local) |
| S3_BUCKET | Bucket para almacenar PDFs |
| S3_ENDPOINT_URL | Endpoint S3 (opcional, útil en local) |
| AWS_ACCESS_KEY_ID / AWS_SECRET_ACCESS_KEY | Claves para AWS o servicios compatibles |

## Puesta en marcha rápida
1) Crear y activar un entorno virtual.
2) Instalar dependencias de app y dev:
```bash
pip install -e .[dev]
```
3) Copiar y completar variables:
```bash
cp .env.example .env
# Edita .env con claves de OpenAI y AWS/local
```
4) Ejecutar el servidor de desarrollo:
```bash
uvicorn app.main:app --reload
```
5) Abrir la documentación interactiva en http://localhost:8000/docs.

## Flujo de uso de la API
1) Subir el PDF una sola vez
- `POST /documents/upload` (multipart/form-data con el archivo PDF)
- Procesa el PDF, calcula hash, sube a S3 y guarda texto/metadata en DynamoDB.
- Respuesta de ejemplo:
```json
{
  "conversation_id": "uuid-vinculada",
  "document_id": "hash-del-pdf",
  "s3_key": "documents/<hash>.pdf",
  "bucket": "doctor-app-uploads"
}
```

2) Chatear sobre el documento
- `POST /chat`
- Cuerpo JSON mínimo:
```json
{
  "conversation_id": "uuid-vinculada",
  "message": "¿Qué significa la TSH alta?",
  "stream": false
}
```
- El historial se reconstruye desde DynamoDB y el contenido del PDF se toma del documento almacenado.
- Con `stream: true` la respuesta llega en texto plano de manera progresiva; al finalizar, se persiste el turno.

## Seguridad y alcance
- El asistente sigue reglas educativas estrictas: no diagnostica, no prescribe, no confirma ni descarta enfermedades, y evita solicitar o repetir datos personales.
- Las respuestas son neutrales, claras y empáticas; añaden advertencias cuando corresponde (ej. consultar a un profesional ante valores alterados).
- Si faltan claves de configuración críticas (ej. `OPENAI_API_KEY`), `/chat` responde con error y detalle legible.

## Pruebas y calidad
```bash
pytest
ruff check .
black .
```

## Solución de problemas
- Verifica que las tablas y el bucket existan (o que los endpoints locales estén activos) antes de iniciar.
- Si usas LocalStack/MinIO, define `DYNAMODB_ENDPOINT_URL` y/o `S3_ENDPOINT_URL` junto con las claves de acceso.
- Revisa los logs de `uvicorn` para errores de conexión a OpenAI o AWS y confirma que las variables de entorno estén cargadas.
