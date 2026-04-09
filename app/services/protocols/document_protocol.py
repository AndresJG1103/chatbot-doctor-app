"""Protocol for document storage and retrieval."""

from typing import Protocol


class DocumentStoreProtocol(Protocol):
    """Abstract interface for storing document metadata and extracted text.
    
    Implementations can use DynamoDB, MongoDB, PostgreSQL, or any other
    database that can store document metadata and text content.
    """

    async def upload_and_index(self, filename: str, content: bytes) -> dict[str, str]:
        """Upload a PDF file, extract text, and store metadata.
        
        This method should:
        1. Generate a unique document_id (typically SHA256 hash for deduplication)
        2. Save the file using the storage backend
        3. Extract text from the PDF
        4. Store metadata and extracted text in the database
        
        Args:
            filename: Original filename (e.g., "report.pdf")
            content: Raw PDF file bytes
            
        Returns:
            Dictionary with document_id and storage information.
            Example: {"document_id": "abc123", "s3_key": "documents/abc123.pdf"}
        """
        ...

    async def get_document(self, document_id: str) -> dict[str, str] | None:
        """Retrieve document metadata and text by ID.
        
        Args:
            document_id: Unique identifier for the document
            
        Returns:
            Dictionary with document fields (document_id, filename, text, etc)
            or None if document doesn't exist
        """
        ...
