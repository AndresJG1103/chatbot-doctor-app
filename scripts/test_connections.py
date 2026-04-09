#!/usr/bin/env python3
"""Test connections to MongoDB and local storage.

Verifies that the application can connect to its backends.
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

import asyncio

from motor.motor_asyncio import AsyncIOMotorClient

from app.config import get_settings


async def test_mongodb() -> bool:
    """Test MongoDB connection."""
    print("🔌 Testing MongoDB connection...")
    settings = get_settings()
    
    try:
        client = AsyncIOMotorClient(settings.mongodb_uri, serverSelectionTimeoutMS=5000)
        # Trigger connection
        await client.admin.command("ping")
        print(f"   ✅ Connected to MongoDB: {settings.mongodb_uri}")
        print(f"   Database: {settings.mongodb_database}")
        client.close()
        return True
    except Exception as e:
        print(f"   ❌ MongoDB connection failed: {e}")
        return False


def test_local_storage() -> bool:
    """Test local storage access."""
    print("\n📁 Testing local storage...")
    settings = get_settings()
    
    try:
        storage_path = Path(settings.local_storage_path)
        storage_path.mkdir(parents=True, exist_ok=True)
        
        # Test write
        test_file = storage_path / "test.txt"
        test_file.write_text("test")
        
        # Test read
        content = test_file.read_text()
        assert content == "test"
        
        # Cleanup
        test_file.unlink()
        
        print(f"   ✅ Local storage accessible: {storage_path.absolute()}")
        return True
    except Exception as e:
        print(f"   ❌ Local storage test failed: {e}")
        return False


async def main() -> None:
    """Main test function."""
    print("=" * 60)
    print("Connection Tests")
    print("=" * 60)
    print()
    
    settings = get_settings()
    print(f"Backend Configuration:")
    print(f"   DATABASE_BACKEND: {settings.database_backend}")
    print(f"   STORAGE_BACKEND: {settings.storage_backend}")
    print()
    
    results = []
    
    if settings.database_backend == "mongodb":
        results.append(await test_mongodb())
    else:
        print("⚠️  Skipping MongoDB test (backend not set to 'mongodb')")
    
    if settings.storage_backend == "local":
        results.append(test_local_storage())
    else:
        print("⚠️  Skipping local storage test (backend not set to 'local')")
    
    print("\n" + "=" * 60)
    if all(results):
        print("✅ All tests passed!")
        print("=" * 60)
    else:
        print("❌ Some tests failed!")
        print("=" * 60)
        sys.exit(1)


if __name__ == "__main__":
    asyncio.run(main())
