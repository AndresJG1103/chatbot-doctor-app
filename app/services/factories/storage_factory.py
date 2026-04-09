"""Factory for storage backend selection."""

from app.config import get_settings
from app.services.local import LocalStorage
from app.services.protocols import StorageProtocol


def create_storage() -> StorageProtocol:
    """Create storage backend based on configuration.
    
    Returns:
        Storage backend implementing StorageProtocol (LocalStorage or S3Storage)
    """
    settings = get_settings()
    
    if settings.storage_backend == "local":
        return LocalStorage(base_path=settings.local_storage_path)
    elif settings.storage_backend == "aws":
        # Import here to avoid boto3 dependency if not using AWS
        from app.services.aws import S3Storage
        
        return S3Storage(
            bucket=settings.s3_bucket,
            region_name=settings.dynamodb_region,
            endpoint_url=settings.s3_endpoint_url,
            aws_access_key_id=settings.aws_access_key_id,
            aws_secret_access_key=settings.aws_secret_access_key,
        )
    else:
        raise ValueError(
            f"Unknown storage backend: {settings.storage_backend}. "
            "Expected 'local' or 'aws'"
        )
