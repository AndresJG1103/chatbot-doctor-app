"""Protocol for conversation metadata storage."""

from typing import Protocol


class ConversationMetaStoreProtocol(Protocol):
    """Abstract interface for storing conversation-level metadata.
    
    Currently stores the relationship between conversations and their
    associated documents. Implementations can use DynamoDB, MongoDB,
    PostgreSQL, or any other database with key-value lookup capability.
    """

    async def set_document(self, conversation_id: str, document_id: str) -> None:
        """Link a conversation to a document.
        
        Args:
            conversation_id: Unique identifier for the conversation
            document_id: Unique identifier for the associated document
        """
        ...

    async def get_document_id(self, conversation_id: str) -> str | None:
        """Get the document ID associated with a conversation.
        
        Args:
            conversation_id: Unique identifier for the conversation
            
        Returns:
            The document_id if found, None otherwise
        """
        ...
