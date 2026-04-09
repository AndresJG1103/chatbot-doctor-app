"""Protocol for file storage backends (S3, local file system, etc)."""

from typing import Protocol


class StorageProtocol(Protocol):
    """Abstract interface for file storage backends.
    
    Implementations can use AWS S3, local file system, MinIO, or any other
    storage backend that can save and retrieve files by ID.
    """

    async def ensure_storage(self) -> None:
        """Ensure storage backend is ready (create bucket, directories, etc)."""
        ...

    async def save_file(self, file_id: str, content: bytes, content_type: str) -> str:
        """Save a file and return its storage key/path.
        
        Args:
            file_id: Unique identifier for the file (typically SHA256 hash)
            content: Raw file bytes
            content_type: MIME type (e.g., "application/pdf")
            
        Returns:
            Storage key or path where the file was saved
        """
        ...

    async def file_exists(self, file_id: str) -> bool:
        """Check if a file exists in storage.
        
        Args:
            file_id: Unique identifier for the file
            
        Returns:
            True if file exists, False otherwise
        """
        ...

    async def get_file_path(self, file_id: str) -> str:
        """Get the path/key where a file is stored.
        
        Args:
            file_id: Unique identifier for the file
            
        Returns:
            Storage path or key for the file
        """
        ...
