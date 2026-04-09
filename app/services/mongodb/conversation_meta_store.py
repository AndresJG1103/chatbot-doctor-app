"""MongoDB implementation of ConversationMetaStoreProtocol."""

from __future__ import annotations

from motor.motor_asyncio import AsyncIOMotorClient


class MongoConversationMetaStore:
    """Stores conversation-level metadata like linked document_id in MongoDB.
    
    Collection schema:
    {
        conversation_id: str,  # Unique
        document_id: str
    }
    """

    def __init__(
        self,
        *,
        mongo_uri: str,
        database_name: str,
        collection_name: str = "conversations_meta",
    ) -> None:
        self.mongo_uri = mongo_uri
        self.database_name = database_name
        self.collection_name = collection_name
        self._client: AsyncIOMotorClient | None = None
        self._collection = None

    def _ensure_client(self) -> None:
        """Lazily initialize MongoDB client."""
        if self._client is None:
            self._client = AsyncIOMotorClient(self.mongo_uri)
            db = self._client[self.database_name]
            self._collection = db[self.collection_name]

    async def set_document(self, conversation_id: str, document_id: str) -> None:
        """Link a conversation to a document (upsert for idempotency)."""
        self._ensure_client()
        
        await self._collection.update_one(
            {"conversation_id": conversation_id},
            {
                "$set": {
                    "conversation_id": conversation_id,
                    "document_id": document_id,
                }
            },
            upsert=True
        )

    async def get_document_id(self, conversation_id: str) -> str | None:
        """Get the document ID associated with a conversation."""
        self._ensure_client()
        
        doc = await self._collection.find_one(
            {"conversation_id": conversation_id},
            {"_id": 0, "document_id": 1}
        )
        return doc.get("document_id") if doc else None
