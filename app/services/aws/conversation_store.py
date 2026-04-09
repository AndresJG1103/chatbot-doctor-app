"""AWS DynamoDB implementation of ConversationStoreProtocol."""

from __future__ import annotations

from datetime import datetime, timezone
from uuid import uuid4

import boto3
from anyio import to_thread
from boto3.dynamodb.conditions import Key


class DynamoDBConversationStore:
    """Persist conversation turns into DynamoDB.

    Uses boto3's sync client under the hood and offloads writes to a worker
    thread so FastAPI's event loop stays responsive.
    """

    def __init__(
        self,
        table_name: str,
        *,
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

    async def load_history(self, conversation_id: str) -> list[dict[str, str]]:
        def _query() -> list[dict[str, str]]:
            result = self._table.query(
                KeyConditionExpression=Key("conversation_id").eq(conversation_id),
                ScanIndexForward=True,
            )
            return result.get("Items", [])

        items = await to_thread.run_sync(_query)
        return [
            {"role": item["role"], "content": item["content"]}
            for item in items
            if "role" in item and "content" in item
        ]

    async def append_turn(
        self,
        conversation_id: str,
        user_content: str,
        assistant_content: str,
    ) -> None:
        timestamp = datetime.now(timezone.utc).isoformat()

        def _write_batch() -> None:
            with self._table.batch_writer(
                overwrite_by_pkeys=("conversation_id", "message_id")
            ) as batch:
                batch.put_item(
                    Item={
                        "conversation_id": conversation_id,
                        "message_id": f"{timestamp}-user",
                        "role": "user",
                        "content": user_content,
                        "created_at": timestamp,
                    }
                )
                batch.put_item(
                    Item={
                        "conversation_id": conversation_id,
                        "message_id": f"{timestamp}-assistant-{uuid4().hex}",
                        "role": "assistant",
                        "content": assistant_content,
                        "created_at": timestamp,
                    }
                )

        await to_thread.run_sync(_write_batch)
