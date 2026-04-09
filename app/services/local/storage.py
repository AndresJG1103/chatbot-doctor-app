"""Local file system storage implementation."""

from __future__ import annotations

from pathlib import Path

from anyio import to_thread


class LocalStorage:
    """File system storage backend for local/self-hosted deployment.
    
    Stores files in a local directory structure:
    {base_path}/documents/{file_id}.pdf
    
    Provides same interface as S3Storage for drop-in replacement.
    """

    def __init__(self, base_path: str) -> None:
        """Initialize local storage.
        
        Args:
            base_path: Root directory for file storage (e.g., "./uploads")
        """
        self.base_path = Path(base_path)
        self.documents_dir = self.base_path / "documents"

    async def ensure_storage(self) -> None:
        """Ensure storage directories exist."""
        def _ensure() -> None:
            self.base_path.mkdir(parents=True, exist_ok=True)
            self.documents_dir.mkdir(parents=True, exist_ok=True)
        
        await to_thread.run_sync(_ensure)

    async def save_file(self, file_id: str, content: bytes, content_type: str) -> str:
        """Save a file to local storage.
        
        Args:
            file_id: Unique identifier (typically SHA256 hash)
            content: File bytes
            content_type: MIME type (e.g., "application/pdf")
            
        Returns:
            Storage key (path relative to base_path)
        """
        # Determine file extension from content type
        extension = ".pdf" if content_type == "application/pdf" else ""
        filename = f"{file_id}{extension}"
        file_path = self.documents_dir / filename
        
        def _write() -> None:
            file_path.write_bytes(content)
        
        await to_thread.run_sync(_write)
        
        # Return storage key (relative path for consistency with S3)
        return f"documents/{filename}"

    async def file_exists(self, file_id: str) -> bool:
        """Check if a file exists in storage.
        
        Args:
            file_id: Unique identifier
            
        Returns:
            True if file exists, False otherwise
        """
        file_path = self.documents_dir / f"{file_id}.pdf"
        
        def _exists() -> bool:
            return file_path.exists()
        
        return await to_thread.run_sync(_exists)

    async def get_file_path(self, file_id: str) -> str:
        """Get the storage key/path for a file.
        
        Args:
            file_id: Unique identifier
            
        Returns:
            Storage key (relative path)
        """
        return f"documents/{file_id}.pdf"

    def get_absolute_path(self, file_id: str) -> Path:
        """Get absolute file system path (useful for reading files).
        
        Args:
            file_id: Unique identifier
            
        Returns:
            Absolute Path object
        """
        return self.documents_dir / f"{file_id}.pdf"
