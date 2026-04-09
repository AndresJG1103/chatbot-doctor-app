"""AWS DynamoDB implementation of ConversationMetaStoreProtocol."""

from __future__ import annotations

import boto3
from anyio import to_thread


class DynamoDBConversationMetaStore:
    """Stores conversation-level metadata like linked document_id in DynamoDB."""

    def __init__(
        self,
        *,
        table_name: str,
        region_name: str | None = None,
        endpoint_url: str | None = None,
        aws_access_key_id: str | None = None,
        aws_secret_access_key: str | None = None,
    ) -> None:
        self.table_name = table_name
        self._resource = boto3.resource(
            "dynamodb",
            region_name=region_name,
            endpoint_url=endpoint_url,
            aws_access_key_id=aws_access_key_id,
            aws_secret_access_key=aws_secret_access_key,
        )
        self._table = self._resource.Table(self.table_name)

    async def set_document(self, conversation_id: str, document_id: str) -> None:
        def _put() -> None:
            self._table.put_item(
                Item={
                    "conversation_id": conversation_id,
                    "document_id": document_id,
                }
            )

        await to_thread.run_sync(_put)

    async def get_document_id(self, conversation_id: str) -> str | None:
        def _get() -> str | None:
            res = self._table.get_item(Key={"conversation_id": conversation_id})
            if not res or "Item" not in res:
                return None
            return res["Item"].get("document_id")

        return await to_thread.run_sync(_get)
