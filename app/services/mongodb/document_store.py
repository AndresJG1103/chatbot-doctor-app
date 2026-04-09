"""MongoDB implementation of DocumentStoreProtocol."""

from __future__ import annotations

from datetime import datetime, timezone
from hashlib import sha256
from io import BytesIO

from anyio import to_thread
from motor.motor_asyncio import AsyncIOMotorClient
from pypdf import PdfReader


class MongoDocumentStore:
    """Handles PDF storage and metadata/text persistence in MongoDB.
    
    Collection schema:
    {
        document_id: str,  # SHA256 hash (unique)
        filename: str,
        file_path: str,  # Path/key in storage backend
        hash: str,
        text: str,  # Extracted text
        created_at: datetime
    }
    """

    def __init__(
        self,
        *,
        mongo_uri: str,
        database_name: str,
        storage_backend,  # StorageProtocol
        collection_name: str = "documents",
    ) -> None:
        self.mongo_uri = mongo_uri
        self.database_name = database_name
        self.collection_name = collection_name
        self.storage_backend = storage_backend
        self._client: AsyncIOMotorClient | None = None
        self._collection = None

    def _ensure_client(self) -> None:
        """Lazily initialize MongoDB client."""
        if self._client is None:
            self._client = AsyncIOMotorClient(self.mongo_uri)
            db = self._client[self.database_name]
            self._collection = db[self.collection_name]

    async def ensure_bucket(self) -> None:
        """Ensure storage backend is ready (for compatibility with existing interface)."""
        await self.storage_backend.ensure_storage()

    async def upload_and_index(self, filename: str, content: bytes) -> dict[str, str]:
        """Upload a PDF file, extract text, and store metadata."""
        self._ensure_client()
        
        # Generate document_id from content hash (deduplication)
        file_hash = sha256(content).hexdigest()
        document_id = file_hash
        
        # Save file using storage backend
        storage_key = await self.storage_backend.save_file(
            file_id=document_id,
            content=content,
            content_type="application/pdf"
        )
        
        # Extract text from PDF
        text = await self._parse_pdf(content)
        
        # Upsert document metadata (idempotent)
        created_at = datetime.now(timezone.utc)
        await self._collection.update_one(
            {"document_id": document_id},
            {
                "$set": {
                    "document_id": document_id,
                    "filename": filename,
                    "file_path": storage_key,
                    "hash": file_hash,
                    "text": text,
                    "created_at": created_at,
                }
            },
            upsert=True
        )
        
        return {
            "document_id": document_id,
            "s3_key": storage_key,  # For compatibility
            "bucket": "local",  # For compatibility
        }

    async def get_document(self, document_id: str) -> dict[str, str] | None:
        """Retrieve document metadata and text by ID."""
        self._ensure_client()
        
        doc = await self._collection.find_one(
            {"document_id": document_id},
            {"_id": 0}
        )
        return doc

    async def _parse_pdf(self, content: bytes) -> str:
        """Extract text from PDF bytes."""
        def _parse() -> str:
            reader = PdfReader(BytesIO(content))
            texts: list[str] = []
            for page in reader.pages:
                page_text = page.extract_text() or ""
                texts.append(page_text)
            return "\n".join(texts).strip()

        return await to_thread.run_sync(_parse)
