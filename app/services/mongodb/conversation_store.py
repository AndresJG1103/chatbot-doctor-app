"""MongoDB implementation of ConversationStoreProtocol."""

from __future__ import annotations

from datetime import datetime, timezone
from uuid import uuid4

from anyio import to_thread
from motor.motor_asyncio import AsyncIOMotorClient


class MongoConversationStore:
    """Persist conversation turns into MongoDB.
    
    Uses Motor (async MongoDB driver) for non-blocking operations.
    Collection schema:
    {
        conversation_id: str,
        message_id: str,  # timestamp-based for ordering
        role: str,  # "user" | "assistant"
        content: str,
        created_at: datetime
    }
    """

    def __init__(
        self,
        *,
        mongo_uri: str,
        database_name: str,
        collection_name: str = "conversations",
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

    async def load_history(self, conversation_id: str) -> list[dict[str, str]]:
        """Load all messages for a conversation in chronological order."""
        self._ensure_client()
        
        cursor = self._collection.find(
            {"conversation_id": conversation_id},
            {"_id": 0, "role": 1, "content": 1, "message_id": 1}
        ).sort("message_id", 1)
        
        items = await cursor.to_list(length=None)
        return [
            {"role": item["role"], "content": item["content"]}
            for item in items
            if "role" in item and "content" in item
        ]

    async def append_turn(
        self,
        conversation_id: str,
        user_content: str,
        assistant_content: str,
    ) -> None:
        """Append a complete turn (user message + assistant response) to conversation."""
        self._ensure_client()
        
        timestamp = datetime.now(timezone.utc).isoformat()
        
        documents = [
            {
                "conversation_id": conversation_id,
                "message_id": f"{timestamp}-user",
                "role": "user",
                "content": user_content,
                "created_at": datetime.now(timezone.utc),
            },
            {
                "conversation_id": conversation_id,
                "message_id": f"{timestamp}-assistant-{uuid4().hex}",
                "role": "assistant",
                "content": assistant_content,
                "created_at": datetime.now(timezone.utc),
            },
        ]
        
        await self._collection.insert_many(documents)
