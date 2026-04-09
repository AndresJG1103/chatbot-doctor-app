"""Factory for database backend selection."""

from app.config import get_settings
from app.services.factories.storage_factory import create_storage
from app.services.protocols import (
    ConversationMetaStoreProtocol,
    ConversationStoreProtocol,
    DocumentStoreProtocol,
)


def create_conversation_store() -> ConversationStoreProtocol:
    """Create conversation store based on configuration.
    
    Returns:
        Conversation store implementing ConversationStoreProtocol
    """
    settings = get_settings()
    
    if settings.database_backend == "mongodb":
        from app.services.mongodb import MongoConversationStore
        
        return MongoConversationStore(
            mongo_uri=settings.mongodb_uri,
            database_name=settings.mongodb_database,
            collection_name="conversations",
        )
    elif settings.database_backend == "dynamodb":
        from app.services.aws import DynamoDBConversationStore
        
        return DynamoDBConversationStore(
            table_name=settings.dynamodb_table,
            region_name=settings.dynamodb_region,
            endpoint_url=settings.dynamodb_endpoint_url,
            aws_access_key_id=settings.aws_access_key_id,
            aws_secret_access_key=settings.aws_secret_access_key,
        )
    else:
        raise ValueError(
            f"Unknown database backend: {settings.database_backend}. "
            "Expected 'mongodb' or 'dynamodb'"
        )


def create_document_store() -> DocumentStoreProtocol:
    """Create document store based on configuration.
    
    Returns:
        Document store implementing DocumentStoreProtocol
    """
    settings = get_settings()
    storage = create_storage()
    
    if settings.database_backend == "mongodb":
        from app.services.mongodb import MongoDocumentStore
        
        return MongoDocumentStore(
            mongo_uri=settings.mongodb_uri,
            database_name=settings.mongodb_database,
            storage_backend=storage,
            collection_name="documents",
        )
    elif settings.database_backend == "dynamodb":
        from app.services.aws import DynamoDBDocumentStore
        
        return DynamoDBDocumentStore(
            documents_table=settings.dynamodb_documents_table,
            bucket=settings.s3_bucket,
            region_name=settings.dynamodb_region,
            dynamodb_endpoint_url=settings.dynamodb_endpoint_url,
            s3_endpoint_url=settings.s3_endpoint_url,
            aws_access_key_id=settings.aws_access_key_id,
            aws_secret_access_key=settings.aws_secret_access_key,
        )
    else:
        raise ValueError(
            f"Unknown database backend: {settings.database_backend}. "
            "Expected 'mongodb' or 'dynamodb'"
        )


def create_conversation_meta_store() -> ConversationMetaStoreProtocol:
    """Create conversation meta store based on configuration.
    
    Returns:
        Conversation meta store implementing ConversationMetaStoreProtocol
    """
    settings = get_settings()
    
    if settings.database_backend == "mongodb":
        from app.services.mongodb import MongoConversationMetaStore
        
        return MongoConversationMetaStore(
            mongo_uri=settings.mongodb_uri,
            database_name=settings.mongodb_database,
            collection_name="conversations_meta",
        )
    elif settings.database_backend == "dynamodb":
        from app.services.aws import DynamoDBConversationMetaStore
        
        return DynamoDBConversationMetaStore(
            table_name=settings.dynamodb_conversations_meta_table,
            region_name=settings.dynamodb_region,
            endpoint_url=settings.dynamodb_endpoint_url,
            aws_access_key_id=settings.aws_access_key_id,
            aws_secret_access_key=settings.aws_secret_access_key,
        )
    else:
        raise ValueError(
            f"Unknown database backend: {settings.database_backend}. "
            "Expected 'mongodb' or 'dynamodb'"
        )
