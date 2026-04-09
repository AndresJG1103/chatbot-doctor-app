#!/usr/bin/env python3
"""Migrate data from AWS (DynamoDB + S3) to MongoDB + Local Storage.

This script reads all data from DynamoDB and S3, then writes it to MongoDB
and local file system. Run this once when migrating from AWS to self-hosted.

Prerequisites:
- AWS credentials configured (for source)
- MongoDB running (for destination)
- Sufficient disk space for PDFs

Usage:
    python scripts/migrate_aws_to_local.py
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

import asyncio
from typing import Any

import boto3
from motor.motor_asyncio import AsyncIOMotorClient

from app.config import get_settings


async def migrate_conversations(
    dynamodb_table: str,
    mongo_uri: str,
    mongo_db: str,
    *,
    aws_region: str,
    aws_endpoint: str | None = None,
    aws_key_id: str | None = None,
    aws_secret: str | None = None,
) -> int:
    """Migrate conversation messages from DynamoDB to MongoDB."""
    print("\n📝 Migrating conversations...")
    
    # Source: DynamoDB
    dynamodb = boto3.resource(
        "dynamodb",
        region_name=aws_region,
        endpoint_url=aws_endpoint,
        aws_access_key_id=aws_key_id,
        aws_secret_access_key=aws_secret,
    )
    table = dynamodb.Table(dynamodb_table)
    
    # Destination: MongoDB
    client = AsyncIOMotorClient(mongo_uri)
    db = client[mongo_db]
    collection = db.conversations
    
    # Scan all items
    response = table.scan()
    items = response.get("Items", [])
    
    # Handle pagination
    while "LastEvaluatedKey" in response:
        response = table.scan(ExclusiveStartKey=response["LastEvaluatedKey"])
        items.extend(response.get("Items", []))
    
    print(f"   Found {len(items)} messages in DynamoDB")
    
    # Insert into MongoDB
    if items:
        # Convert DynamoDB items to MongoDB format
        mongo_docs = []
        for item in items:
            doc = {
                "conversation_id": item["conversation_id"],
                "message_id": item["message_id"],
                "role": item["role"],
                "content": item["content"],
                "created_at": item.get("created_at"),
            }
            mongo_docs.append(doc)
        
        await collection.insert_many(mongo_docs)
        print(f"   ✅ Migrated {len(mongo_docs)} messages")
    
    client.close()
    return len(items)


async def migrate_documents(
    dynamodb_table: str,
    s3_bucket: str,
    mongo_uri: str,
    mongo_db: str,
    local_storage_path: str,
    *,
    aws_region: str,
    dynamodb_endpoint: str | None = None,
    s3_endpoint: str | None = None,
    aws_key_id: str | None = None,
    aws_secret: str | None = None,
) -> int:
    """Migrate documents from DynamoDB + S3 to MongoDB + Local Storage."""
    print("\n📄 Migrating documents...")
    
    # Source: DynamoDB
    dynamodb = boto3.resource(
        "dynamodb",
        region_name=aws_region,
        endpoint_url=dynamodb_endpoint,
        aws_access_key_id=aws_key_id,
        aws_secret_access_key=aws_secret,
    )
    table = dynamodb.Table(dynamodb_table)
    
    # Source: S3
    s3 = boto3.client(
        "s3",
        region_name=aws_region,
        endpoint_url=s3_endpoint,
        aws_access_key_id=aws_key_id,
        aws_secret_access_key=aws_secret,
    )
    
    # Destination: MongoDB
    client = AsyncIOMotorClient(mongo_uri)
    db = client[mongo_db]
    collection = db.documents
    
    # Destination: Local file system
    storage_path = Path(local_storage_path) / "documents"
    storage_path.mkdir(parents=True, exist_ok=True)
    
    # Scan all documents
    response = table.scan()
    items = response.get("Items", [])
    
    while "LastEvaluatedKey" in response:
        response = table.scan(ExclusiveStartKey=response["LastEvaluatedKey"])
        items.extend(response.get("Items", []))
    
    print(f"   Found {len(items)} documents in DynamoDB")
    
    # Migrate each document
    migrated = 0
    for item in items:
        document_id = item["document_id"]
        s3_key = item.get("s3_key", f"documents/{document_id}.pdf")
        
        # Download PDF from S3
        try:
            s3_obj = s3.get_object(Bucket=s3_bucket, Key=s3_key)
            pdf_content = s3_obj["Body"].read()
            
            # Save to local file system
            local_file = storage_path / f"{document_id}.pdf"
            local_file.write_bytes(pdf_content)
            
            # Insert metadata into MongoDB
            mongo_doc = {
                "document_id": document_id,
                "filename": item.get("filename", "unknown.pdf"),
                "file_path": f"documents/{document_id}.pdf",
                "hash": item.get("hash", document_id),
                "text": item.get("text", ""),
                "created_at": item.get("created_at"),
            }
            await collection.insert_one(mongo_doc)
            
            migrated += 1
            print(f"   ✅ Migrated {document_id}")
        except Exception as e:
            print(f"   ❌ Failed to migrate {document_id}: {e}")
    
    print(f"   ✅ Migrated {migrated}/{len(items)} documents")
    
    client.close()
    return migrated


async def migrate_conversations_meta(
    dynamodb_table: str,
    mongo_uri: str,
    mongo_db: str,
    *,
    aws_region: str,
    aws_endpoint: str | None = None,
    aws_key_id: str | None = None,
    aws_secret: str | None = None,
) -> int:
    """Migrate conversation metadata from DynamoDB to MongoDB."""
    print("\n🔗 Migrating conversation metadata...")
    
    # Source: DynamoDB
    dynamodb = boto3.resource(
        "dynamodb",
        region_name=aws_region,
        endpoint_url=aws_endpoint,
        aws_access_key_id=aws_key_id,
        aws_secret_access_key=aws_secret,
    )
    table = dynamodb.Table(dynamodb_table)
    
    # Destination: MongoDB
    client = AsyncIOMotorClient(mongo_uri)
    db = client[mongo_db]
    collection = db.conversations_meta
    
    # Scan all items
    response = table.scan()
    items = response.get("Items", [])
    
    while "LastEvaluatedKey" in response:
        response = table.scan(ExclusiveStartKey=response["LastEvaluatedKey"])
        items.extend(response.get("Items", []))
    
    print(f"   Found {len(items)} metadata entries in DynamoDB")
    
    # Insert into MongoDB
    if items:
        mongo_docs = [
            {
                "conversation_id": item["conversation_id"],
                "document_id": item["document_id"],
            }
            for item in items
        ]
        await collection.insert_many(mongo_docs)
        print(f"   ✅ Migrated {len(mongo_docs)} metadata entries")
    
    client.close()
    return len(items)


async def main() -> None:
    """Main migration function."""
    print("=" * 60)
    print("AWS → MongoDB + Local Storage Migration")
    print("=" * 60)
    
    settings = get_settings()
    
    # Verify AWS backend is configured
    if not settings.dynamodb_table or not settings.s3_bucket:
        print("\n❌ AWS configuration missing!")
        print("   Set DYNAMODB_TABLE and S3_BUCKET in .env")
        sys.exit(1)
    
    print(f"\n📦 Source (AWS):")
    print(f"   DynamoDB Region: {settings.dynamodb_region}")
    print(f"   Conversations Table: {settings.dynamodb_table}")
    print(f"   Documents Table: {settings.dynamodb_documents_table}")
    print(f"   Meta Table: {settings.dynamodb_conversations_meta_table}")
    print(f"   S3 Bucket: {settings.s3_bucket}")
    
    print(f"\n🎯 Destination (Local):")
    print(f"   MongoDB URI: {settings.mongodb_uri}")
    print(f"   MongoDB Database: {settings.mongodb_database}")
    print(f"   Local Storage: {settings.local_storage_path}")
    
    # Confirm before proceeding
    response = input("\n⚠️  Proceed with migration? (yes/no): ")
    if response.lower() != "yes":
        print("Migration cancelled.")
        sys.exit(0)
    
    try:
        # Migrate conversations
        conv_count = await migrate_conversations(
            dynamodb_table=settings.dynamodb_table,
            mongo_uri=settings.mongodb_uri,
            mongo_db=settings.mongodb_database,
            aws_region=settings.dynamodb_region,
            aws_endpoint=settings.dynamodb_endpoint_url,
            aws_key_id=settings.aws_access_key_id,
            aws_secret=settings.aws_secret_access_key,
        )
        
        # Migrate documents
        doc_count = await migrate_documents(
            dynamodb_table=settings.dynamodb_documents_table,
            s3_bucket=settings.s3_bucket,
            mongo_uri=settings.mongodb_uri,
            mongo_db=settings.mongodb_database,
            local_storage_path=settings.local_storage_path,
            aws_region=settings.dynamodb_region,
            dynamodb_endpoint=settings.dynamodb_endpoint_url,
            s3_endpoint=settings.s3_endpoint_url,
            aws_key_id=settings.aws_access_key_id,
            aws_secret=settings.aws_secret_access_key,
        )
        
        # Migrate conversation metadata
        meta_count = await migrate_conversations_meta(
            dynamodb_table=settings.dynamodb_conversations_meta_table,
            mongo_uri=settings.mongodb_uri,
            mongo_db=settings.mongodb_database,
            aws_region=settings.dynamodb_region,
            aws_endpoint=settings.dynamodb_endpoint_url,
            aws_key_id=settings.aws_access_key_id,
            aws_secret=settings.aws_secret_access_key,
        )
        
        print("\n" + "=" * 60)
        print("✨ Migration Complete!")
        print("=" * 60)
        print(f"   Conversations: {conv_count} messages")
        print(f"   Documents: {doc_count} PDFs")
        print(f"   Metadata: {meta_count} entries")
        print("\n💡 Next steps:")
        print("   1. Verify data in MongoDB")
        print("   2. Check files in local storage")
        print("   3. Update .env to use MongoDB backend")
        print("   4. Test the API with migrated data")
        
    except Exception as e:
        print(f"\n❌ Migration failed: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)


if __name__ == "__main__":
    asyncio.run(main())
