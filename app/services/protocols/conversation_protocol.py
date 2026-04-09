"""Protocol for conversation history storage."""

from typing import Protocol


class ConversationStoreProtocol(Protocol):
    """Abstract interface for storing conversation message history.
    
    Implementations can use DynamoDB, MongoDB, PostgreSQL, or any other
    database that can store and retrieve ordered message sequences.
    """

    async def load_history(self, conversation_id: str) -> list[dict[str, str]]:
        """Load all messages for a conversation in chronological order.
        
        Args:
            conversation_id: Unique identifier for the conversation
            
        Returns:
            List of messages, each with 'role' and 'content' keys.
            Example: [{"role": "user", "content": "Hello"}, ...]
        """
        ...

    async def append_turn(
        self,
        conversation_id: str,
        user_content: str,
        assistant_content: str,
    ) -> None:
        """Append a complete turn (user message + assistant response) to conversation.
        
        Args:
            conversation_id: Unique identifier for the conversation
            user_content: User's message text
            assistant_content: Assistant's response text
        """
        ...
