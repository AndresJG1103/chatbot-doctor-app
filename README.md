# Doctor Chat API

API de chat informativa construida con FastAPI y LangChain. Permite cargar un examen médico en PDF y conversar sobre él usando modelos de OpenAI. El asistente explica los parámetros de forma educativa sin emitir diagnósticos.

## Características

- Respuestas educativas y empáticas sobre exámenes médicos, sin diagnósticos.
- Ingesta de PDF con extracción de texto y deduplicación por hash SHA-256.
- Historial de conversación persistente por `conversation_id`.
- Respuestas en modo normal o **streaming** (SSE).
- Dos backends soportados: **MongoDB + File System** ⭐ (recomendado) o **DynamoDB + S3** (AWS/legacy).

## Arquitectura

```
app/
├── main.py              # FastAPI app, registra routers y endpoint /health
├── config.py            # Configuración vía Pydantic Settings + @lru_cache
├── api/
│   ├── chat.py          # POST /chat  — cadena LangChain con historial
│   └── documents.py     # POST /documents/upload — ingesta de PDF
└── services/
    ├── factories/        # Selección de backend según variables de entorno
    ├── mongodb/          # Implementaciones MongoDB (recomendado)
    ├── local/            # Almacenamiento en file system local
    ├── aws/              # Implementaciones DynamoDB + S3 (legacy)
    └── protocols/        # Interfaces (Protocol classes)
```

**Flujo de petición:**
1. `POST /documents/upload` → parsea el PDF con pypdf, calcula hash para deduplicación, guarda el archivo y el texto extraído, devuelve un `conversation_id`.
2. `POST /chat` → carga el texto del documento e historial, construye la cadena LangChain, invoca el modelo OpenAI y persiste el turno.

---

## 🖥️ Desarrollo Local

### Requisitos previos
- Python ≥ 3.10
- Docker (para MongoDB local)

```bash
# 1. Clonar e instalar dependencias (incluye herramientas de dev)
pip install -e .[dev]

# 2. Levantar MongoDB local
docker run -d -p 27017:27017 --name mongo-local mongo:7

# 3. Configurar variables de entorno
cp .env.example .env
# Abrir .env y completar al menos OPENAI_API_KEY
# Los valores por defecto ya apuntan a MongoDB local y storage local

# 4. Crear índices en MongoDB
python scripts/setup_mongodb.py

# 5. Iniciar servidor con recarga automática
uvicorn app.main:app --reload
```

La API estará disponible en:
- **API:** `http://localhost:8000`
- **Docs (Swagger):** `http://localhost:8000/docs`

---

## 🚀 Producción con Docker Compose

El stack completo (API + MongoDB) se levanta con un solo comando.

```bash
# 1. Copiar y configurar variables de producción
cp .env.docker.example .env.docker
# Editar .env.docker y añadir tu OPENAI_API_KEY

# 2. Construir e iniciar los servicios en segundo plano
docker-compose up -d --build

# 3. Verificar que los servicios están corriendo
docker-compose ps

# 4. Ver logs en tiempo real (opcional)
docker-compose logs -f api
```

La API estará disponible en:
- **API:** `http://localhost:8001`
- **Docs (Swagger):** `http://localhost:8001/docs`

> **Nota:** Docker Compose expone el puerto **8001** externamente (mapea `8001 → 8000` dentro del contenedor).

### Detener servicios

```bash
docker-compose down          # Detiene servicios (preserva datos)
docker-compose down -v       # Detiene y elimina volúmenes (borra datos)
```

---

## Variables de Entorno

### MongoDB + Local (Recomendado)

```bash
DATABASE_BACKEND=mongodb
STORAGE_BACKEND=local
MONGODB_URI=mongodb://localhost:27017   # En Docker Compose: mongodb://mongo:27017
MONGODB_DATABASE=doctor_app
LOCAL_STORAGE_PATH=./uploads            # En Docker Compose: /app/uploads
OPENAI_API_KEY=sk-your-key
OPENAI_MODEL=gpt-4o-mini               # Opcional, por defecto gpt-4o-mini
TEMPERATURE=0.2                         # Opcional, rango 0.0–2.0
```

### AWS DynamoDB + S3 (Legacy)

```bash
DATABASE_BACKEND=dynamodb
STORAGE_BACKEND=aws
AWS_REGION=us-east-1
AWS_ACCESS_KEY_ID=your-access-key
AWS_SECRET_ACCESS_KEY=your-secret-key
DYNAMODB_TABLE=doctor-app-conversations
DYNAMODB_DOCUMENTS_TABLE=doctor-app-documents
DYNAMODB_CONVERSATIONS_META_TABLE=doctor-app-conversations-meta
S3_BUCKET=doctor-app-uploads
```

Ver [.env.example](./.env.example) y [.env.docker.example](./.env.docker.example) para configuración completa.

---

## Uso de la API

### 1. Subir el PDF

```http
POST /documents/upload
Content-Type: multipart/form-data

file=<archivo.pdf>
```

Respuesta:
```json
{
  "conversation_id": "a1b2c3d4e5f6...",
  "document_id": "sha256-hash-del-pdf",
  "s3_key": "documents/<hash>.pdf",
  "bucket": "local"
}
```

### 2. Chatear sobre el documento

```http
POST /chat
Content-Type: application/json

{
  "conversation_id": "a1b2c3d4e5f6...",
  "message": "¿Qué significa la TSH alta?",
  "stream": false
}
```

Con `"stream": true` la respuesta llega en texto plano de forma progresiva (Server-Sent Events). Al finalizar se persiste el turno en la base de datos.

---

## Pruebas y Calidad de Código

```bash
pytest                      # Ejecutar todos los tests
pytest tests/test_health.py # Archivo específico
pytest -k test_chat         # Por nombre de test

ruff check .                # Linter
ruff check . --fix          # Lint con auto-corrección
black .                     # Formateador
```

---

## 🛠️ Scripts de Administración

```bash
python scripts/setup_mongodb.py         # Crear índices en MongoDB
python scripts/test_connections.py      # Verificar conexiones (MongoDB, OpenAI)
python scripts/migrate_aws_to_local.py  # Migrar datos de AWS → Local
bash scripts/docker_build.sh            # Build manual de la imagen Docker
```

---

## Seguridad y Alcance

- El asistente no diagnostica, no prescribe ni confirma/descarta enfermedades.
- Las respuestas son educativas, neutrales y empáticas, con advertencias cuando hay valores alterados.
- Si falta `OPENAI_API_KEY`, `/chat` responde con un error legible.

---

## 📚 Documentación Adicional

- **[docs/aws-services.md](./docs/aws-services.md)** — Arquitectura AWS (legacy)
- **[docs/architecture-diagrams.md](./docs/architecture-diagrams.md)** — Diagramas de flujos
- **[docs/migration/](./docs/migration/)** — Guía de migración AWS → MongoDB + Local

---

## Solución de Problemas

| Síntoma | Solución |
|---------|----------|
| `Connection refused` al iniciar | Verifica que MongoDB esté corriendo: `docker-compose ps` o `docker ps` |
| Error de OpenAI API | Revisa que `OPENAI_API_KEY` esté configurada en `.env` o `.env.docker` |
| Puerto 8001 no responde | Comprueba que el contenedor `api` esté `healthy`: `docker-compose ps` |
| Permisos en `uploads/` | Ejecuta `chmod -R 755 uploads/` (Linux/macOS) |
| Tests fallan con MongoDB | Los tests usan `mongomock-motor`; instala con `pip install -e .[dev]` |
