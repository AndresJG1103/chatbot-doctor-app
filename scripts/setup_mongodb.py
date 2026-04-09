#!/usr/bin/env python3
"""Setup MongoDB indexes for optimal performance.

Run this script after deploying MongoDB to create necessary indexes.
"""

import sys
from pathlib import Path

# Add app directory to path
sys.path.insert(0, str(Path(__file__).parent.parent))

from pymongo import MongoClient, ASCENDING
from app.config import get_settings


def setup_indexes() -> None:
    """Create MongoDB indexes for all collections."""
    settings = get_settings()
    
    # Check if MongoDB backend is configured
    if settings.database_backend != "mongodb":
        print(f"❌ DATABASE_BACKEND is '{settings.database_backend}', expected 'mongodb'")
        print("   Update your .env file to use MongoDB")
        sys.exit(1)
    
    print(f"🔌 Connecting to MongoDB: {settings.mongodb_uri}")
    client = MongoClient(settings.mongodb_uri)
    db = client[settings.mongodb_database]
    
    print(f"📦 Database: {settings.mongodb_database}\n")
    
    # Conversations collection
    print("📝 Setting up 'conversations' collection...")
    conversations = db.conversations
    conversations.create_index(
        [("conversation_id", ASCENDING), ("message_id", ASCENDING)],
        name="idx_conversation_timeline"
    )
    print("   ✅ Created compound index: (conversation_id, message_id)")
    
    # Documents collection
    print("\n📄 Setting up 'documents' collection...")
    documents = db.documents
    documents.create_index(
        [("document_id", ASCENDING)],
        unique=True,
        name="idx_document_id_unique"
    )
    print("   ✅ Created unique index: document_id")
    
    # Conversations meta collection
    print("\n🔗 Setting up 'conversations_meta' collection...")
    conversations_meta = db.conversations_meta
    conversations_meta.create_index(
        [("conversation_id", ASCENDING)],
        unique=True,
        name="idx_conversation_id_unique"
    )
    print("   ✅ Created unique index: conversation_id")
    
    # Optional: Reverse lookup index for analytics
    conversations_meta.create_index(
        [("document_id", ASCENDING)],
        name="idx_document_id_lookup"
    )
    print("   ✅ Created index for reverse lookup: document_id")
    
    print("\n✨ All indexes created successfully!")
    print("\n📊 Index Summary:")
    
    for collection_name in ["conversations", "documents", "conversations_meta"]:
        collection = db[collection_name]
        indexes = collection.index_information()
        print(f"\n   {collection_name}:")
        for idx_name, idx_info in indexes.items():
            if idx_name != "_id_":  # Skip default _id index
                keys = idx_info.get("key", [])
                unique = " [UNIQUE]" if idx_info.get("unique") else ""
                print(f"      • {idx_name}: {keys}{unique}")
    
    client.close()
    print("\n✅ Done!")


if __name__ == "__main__":
    try:
        setup_indexes()
    except Exception as e:
        print(f"\n❌ Error: {e}")
        sys.exit(1)
